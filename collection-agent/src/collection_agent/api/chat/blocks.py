"""Structured answer blocks, built by the SERVER from a turn's tool results
(research R6; contracts/chat-api-v1.md §1).

Invariant: nothing here reads assistant text. Every identifier, link and
count in a block is copied from a tool payload, or read from the snapshot
record a tool-supplied `instance_id` names — the 019 discipline applied to
a new surface.
"""

from __future__ import annotations

import json
from typing import Any

from collection_agent.api.chat.models import (
    PlaylistBlock,
    PlaylistLink,
    PlaylistSkipped,
    RecordRow,
    RecordsBlock,
)
from collection_agent.snapshot.store import SnapshotStore

LISTING_TOOLS = ("filter_records", "top_n")
PLAYLIST_TOOL = "playlist_links"


def tool_results(turn_messages: list[dict[str, Any]]) -> list[tuple[str, dict]]:
    """(tool name, parsed result) in call order for one turn's messages."""
    names: dict[str, str] = {}
    out: list[tuple[str, dict]] = []
    for msg in turn_messages:
        if msg.get("role") == "assistant":
            for call in msg.get("tool_calls") or []:
                names[call["id"]] = call["function"]["name"]
        elif msg.get("role") == "tool":
            name = names.get(msg.get("tool_call_id", ""))
            if name is None:
                continue
            try:
                payload = json.loads(msg.get("content") or "{}")
            except (TypeError, ValueError):
                continue
            if isinstance(payload, dict):
                out.append((name, payload))
    return out


def _listing(name: str, payload: dict) -> tuple[list[dict], int, bool] | None:
    """(entries, count, truncated) of a listing payload, or None."""
    if name == "filter_records":
        entries = payload.get("matches") or []
        if entries:
            return entries, int(payload.get("count", len(entries))), bool(
                payload.get("truncated", False)
            )
        fallback = payload.get("fallback_matches") or []
        if fallback:
            count = int(payload.get("fallback_count", len(fallback)))
            return fallback, count, count > len(fallback)
        return None
    if name == "top_n":
        items = payload.get("items") or []
        if items:
            return items, len(items), False
    return None


def _records_block(
    entries: list[dict], count: int, truncated: bool, store: SnapshotStore
) -> RecordsBlock | None:
    snap = store.load()
    if snap is None:
        return None
    by_instance = {rec.instance_id: rec for rec in snap.records}
    folder_names = {f.folder_id: f.name for f in snap.folders}
    rows: list[RecordRow] = []
    for entry in entries:
        instance_id = entry.get("instance_id")
        release_url = entry.get("release_url")
        if not isinstance(instance_id, int) or not release_url:
            continue
        rec = by_instance.get(instance_id)
        if rec is None:  # gone from the snapshot since the tool ran
            continue
        rows.append(
            RecordRow(
                instance_id=instance_id,
                release_url=release_url,
                title=rec.title,
                artists=list(rec.artists),
                year=rec.year,
                folder_id=rec.folder_id,
                folder=folder_names.get(rec.folder_id),
                thumb_url=rec.thumb_url,
            )
        )
    if not rows:
        return None
    return RecordsBlock(count=count, truncated=truncated, rows=rows)


def _playlist_block(payload: dict) -> PlaylistBlock | None:
    links = payload.get("links") or []
    if not links:
        return None
    return PlaylistBlock(
        name=payload.get("suggested_name") or None,
        links=[
            PlaylistLink(
                url=link["url"],
                label=str(link.get("label", "")),
                video_count=int(link.get("video_count", 0)),
            )
            for link in links
            if link.get("url")
        ],
        record_count=int(payload.get("covered_record_count", 0)),
        video_count=int(payload.get("total_videos", 0)),
        skipped=[
            PlaylistSkipped(
                display=str(item.get("display", "")),
                reason=str(item.get("reason", "")),
            )
            for item in payload.get("skipped_records") or []
        ],
    )


def build_blocks(turn_messages: list[dict[str, Any]], store: SnapshotStore) -> list:
    """Blocks for one turn: the playlist the turn built (if any), else the
    LAST listing it produced. A turn with neither has no blocks."""
    results = tool_results(turn_messages)
    for name, payload in reversed(results):
        if name == PLAYLIST_TOOL:
            block = _playlist_block(payload)
            if block is not None:
                return [block]
    for name, payload in reversed(results):
        if name in LISTING_TOOLS:
            listing = _listing(name, payload)
            if listing is None:
                continue
            block = _records_block(*listing, store)
            return [block] if block is not None else []
    return []
