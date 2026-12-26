"""The collection's state, said to the model on every turn (031,
agent-tools delta 22).

Built from the same status the app's header shows, so a number the chat
states is the header's number. Facts only — no catalog or attribute prose
(Constitution VII(b)). Sent with the turn, never stored.
"""

from __future__ import annotations

from typing import Any

PENDING_RULE = (
    "Tools read the synced copy only: they cannot list or count those "
    "records. When the user asks how many records they have, or for all "
    "of them, give the total and say how many of them are waiting for a "
    "sync — never answer as if they did not exist."
)


def facts_line(state: Any | None) -> str:
    """`state` is the platform's collection state view (`state`,
    `record_count`, `pending_adds`); None when it cannot be read."""
    if state is None:
        return ""
    kind = state.state
    pending = state.pending_adds
    total = state.record_count
    head = "Collection facts for this turn (the app's own status): "
    if kind == "missing":
        return head + (
            "the collection has never been synced here, so there is no data "
            "to answer from. Say so and offer to sync."
        )
    synced = (total or 0) - (pending or 0)
    if kind == "current":
        return head + (
            f"the synced copy holds {synced} records and is up to date. "
            f"The collection has {synced} records."
        )
    if kind == "incomplete":
        return head + (
            f"the last sync did not finish: {synced} records are synced so "
            "far and the collection may have more. Never give that number as "
            "the collection's total without saying so."
        )
    if pending:
        added = "record was" if pending == 1 else "records were"
        return head + (
            f"the synced copy holds {synced} records; {pending} more {added} "
            f"added by scanning and are not in it yet. The collection has "
            f"{total} records: {synced} synced + {pending} waiting for a "
            f"sync. {PENDING_RULE}"
        )
    return head + (
        f"the synced copy holds {synced} records, and the collection changed "
        "after it was taken: how many records were added since is not known. "
        f"The collection has at least {synced} records. {PENDING_RULE}"
    )
