"""Snapshot serving guard shared by every read tool (contracts/agent-tools.md §1).

Serving rules (FR-003b/c, US1 scenario 8, edge case №1):
- no snapshot        → blocked: "sync required" signal
- synced but empty   → blocked: explicit empty-collection signal (never a
                       zero-bucket distribution / division by zero)
- partial            → served WITH a partial-data warning on every result
- stale              → served with a staleness note (age disclosed)
- complete           → served; age available on request
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from collection_agent.models import CollectionRecord, Completeness, Snapshot
from collection_agent.settings import Settings
from collection_agent.snapshot.store import SnapshotStore


@dataclass
class ServeContext:
    snapshot: Snapshot | None
    warnings: list[str] = field(default_factory=list)
    blocked: dict[str, Any] | None = None  # tool must return this verbatim


def load_for_serving(store: SnapshotStore) -> ServeContext:
    snap = store.load()
    if snap is None:
        return ServeContext(
            snapshot=None,
            blocked={
                "error": "sync_required",
                "detail": "No collection snapshot exists yet. Offer to run a "
                "sync (start_sync) — it reads the whole collection from "
                "Discogs and takes minutes.",
            },
        )
    if (
        snap.meta.instance_count == 0 or not snap.records
    ) and snap.meta.completeness == Completeness.STALE:
        # 031 (agent-tools delta 21): empty when it was synced, changed
        # since — reporting "empty" would deny records the user just added
        return ServeContext(
            snapshot=snap,
            blocked={
                "error": "pending_only",
                "detail": "The synced copy of the collection holds 0 records, "
                "but the collection changed after it was taken: records were "
                "added (for example by scanning) and are not in the synced "
                "copy yet. Do NOT say the collection is empty. Say that the "
                "records added since the last sync cannot be listed or "
                "analyzed until the collection is synced again, and offer to "
                "sync (start_sync).",
            },
        )
    if snap.meta.instance_count == 0 or not snap.records:
        return ServeContext(
            snapshot=snap,
            blocked={
                "error": "empty_collection",
                "detail": "The synced collection contains 0 records. Explain "
                "that there is nothing to analyze (the account's collection "
                "is empty or not visible to this token) — do not present "
                "zero-valued statistics.",
            },
        )

    warnings: list[str] = []
    age = _age_hours(store)
    if snap.meta.completeness == Completeness.PARTIAL:
        warnings.append(
            f"snapshot is PARTIAL ({snap.meta.enriched_count}/"
            f"{snap.meta.unique_release_count} releases enriched) — results "
            "may be incomplete; recommend finishing the sync"
        )
    elif snap.meta.completeness == Completeness.STALE:
        warnings.append(
            f"snapshot is STALE (synced {age}h ago; the collection changed "
            "since) — recommend a refresh"
        )
    return ServeContext(snapshot=snap, warnings=warnings)


def _age_hours(store: SnapshotStore) -> float | None:
    age = store.sync_age()
    return round(age.total_seconds() / 3600, 1) if age else None


def release_page_url_for_id(settings: Settings, release_id: int) -> str:
    """The ONLY code site that knows the release-page URL shape (019/020
    single-site discipline; 026 scan candidates reuse it). Built from a
    genuine `release_id`, never any other id space."""
    return f"{settings.discogs_web_base_url.rstrip('/')}/release/{release_id}"


def master_page_url(settings: Settings, master_id: int) -> str:
    """The ONLY code site that knows the master-page URL shape (026,
    amendment-022-scan-api-3 delta 1). Built from a genuine `master_id`
    received verbatim from Discogs — never constructed for masterless
    releases (callers gate on the id's presence)."""
    return f"{settings.discogs_web_base_url.rstrip('/')}/master/{master_id}"


def collection_page_url(settings: Settings, username: str) -> str:
    """The ONLY code site that knows the collection-page URL shape (028,
    contracts/web-ui-api.md §3; 019 single-site discipline). Built from
    the live-resolved identity username, served verbatim to the page —
    the page never assembles Discogs URLs client-side."""
    return f"{settings.discogs_web_base_url.rstrip('/')}/user/{username}/collection"


def release_page_url(settings: Settings, record: CollectionRecord) -> str:
    """The record's Discogs release-page URL (019, agent-tools deltas 6–8).

    Built from `release_id` (sync instance pass — present in every snapshot
    state), NEVER `instance_id`: the two live in different id spaces, and
    pasting an instance id into this path was exactly the 018-replay
    invented-URL incident. Every listing entry carries this field so the
    LLM never constructs a URL itself (ground rule 1).
    """
    return release_page_url_for_id(settings, record.release_id)


def with_warnings(ctx: ServeContext, payload: dict[str, Any]) -> dict[str, Any]:
    """Attach serving warnings to a tool payload (relayed by the LLM per the
    system prompt's ground rule 2)."""
    if ctx.warnings:
        payload["warnings"] = [*ctx.warnings, *payload.get("warnings", [])]
    return payload
