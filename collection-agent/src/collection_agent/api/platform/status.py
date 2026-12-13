"""App-wide collection status in user-facing states (research R8).

Pure mapping over facts the backend already holds — the snapshot's
completeness, the sync runner's last state, and the scan session's own
adds. Zero Discogs requests.
"""

from __future__ import annotations

from collection_agent.api.platform.models import CollectionStateView
from collection_agent.scan.session import ScanSession
from collection_agent.snapshot.store import SnapshotStore


def session_added_instances(session: ScanSession) -> list[int]:
    return [
        entry.instance_id
        for entry in session.log
        if entry.outcome == "added" and entry.instance_id is not None
    ]


def collection_state(
    store: SnapshotStore, session: ScanSession, last_sync_state: str
) -> CollectionStateView:
    snap = store.load()
    if snap is None:
        return CollectionStateView(state="missing")
    completeness = snap.meta.completeness.value
    known = {rec.instance_id for rec in snap.records}
    added = session_added_instances(session)
    pending = sum(1 for iid in added if iid not in known)

    if completeness == "partial":
        state = "incomplete"
    elif completeness == "stale":
        state = (
            "changed_during_sync" if last_sync_state == "stale" else "pending_changes"
        )
    else:
        state = "current"

    pending_adds: int | None
    if state == "pending_changes":
        # stale for a reason this session can count ⇒ a number; otherwise
        # (restart since the adds, or a write from elsewhere) ⇒ unknown
        pending_adds = pending if pending > 0 else None
    elif state == "current":
        pending_adds = 0
    else:
        pending_adds = pending if pending > 0 else None

    return CollectionStateView(
        state=state,
        record_count=snap.meta.instance_count + (pending_adds or 0),
        synced_at=snap.meta.synced_at,
        pending_adds=pending_adds,
    )
