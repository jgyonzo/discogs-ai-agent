"""A move plan for records added by scanning in the current session
(research R7; contracts/chat-api-v1.md §3; agent-tools delta 17).

The request names scans and a folder; every id that reaches the plan comes
from the server's own session log. The plan is parked in the single
pending slot and executes only through the existing confirm gate.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from collection_agent.models import PlannedMove, WritePlan
from collection_agent.scan.session import ScanSession
from collection_agent.tools.organize import TargetResolution, resolve_target_folder


def resolve_scans(
    session: ScanSession, scan_ids: list[str], from_folder_id: int
) -> tuple[list[PlannedMove], list[str]]:
    """(moves, not_found) — only `added` outcomes with a journaled
    instance resolve; duplicates in the request collapse."""
    added = {
        entry.scan_id: entry
        for entry in session.log
        if entry.outcome == "added"
        and entry.instance_id is not None
        and entry.release_id is not None
    }
    moves: list[PlannedMove] = []
    not_found: list[str] = []
    seen: set[str] = set()
    for scan_id in scan_ids:
        if scan_id in seen:
            continue
        seen.add(scan_id)
        entry = added.get(scan_id)
        if entry is None:
            not_found.append(scan_id)
            continue
        moves.append(
            PlannedMove(
                instance_id=entry.instance_id,
                release_id=entry.release_id,
                display=entry.release_title or f"release {entry.release_id}",
                from_folder_id=from_folder_id,
            )
        )
    return moves, not_found


def resolve_destination(
    client_factory: Callable[[], Any],
    username: str,
    name: str,
    create_if_missing: bool,
) -> TargetResolution:
    """Live folder read (never the snapshot — the rule for writes)."""
    client = client_factory()
    try:
        live_folders = client.get_folders(username)
    finally:
        close = getattr(client, "close", None)
        if close:
            close()
    return resolve_target_folder(live_folders, name, create_if_missing)


def build_plan(moves: list[PlannedMove], resolution: TargetResolution) -> WritePlan:
    assert resolution.target is not None
    return WritePlan(target_folder=resolution.target, moves=moves)
