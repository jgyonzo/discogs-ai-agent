"""Per-transcript-entry extras the 028 transcript cannot carry without
changing the unversioned history response: structured blocks, for a plan
result its destination, and when each entry was first seen (so a client
can interleave the conversation with what other sections did). Process-lived, like the transcript."""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import datetime, timezone
from typing import Any

from collection_agent.api.chat.blocks import build_blocks
from collection_agent.snapshot.store import SnapshotStore


class ThreadExtras:
    def __init__(
        self,
        store: SnapshotStore,
        clock: Callable[[], datetime] = lambda: datetime.now(timezone.utc),
    ):
        self._store = store
        self._clock = clock
        self._seen: dict[int, str] = {}
        self._blocks: dict[int, list] = {}
        self._plan_targets: dict[int, str] = {}
        self._local = threading.local()

    # `WebChat.turn_observer` — called under the chat lock, in the thread
    # that ran the turn
    def observe_turn(self, turn_messages: list[dict[str, Any]], index: int) -> None:
        blocks = build_blocks(turn_messages, self._store)
        if blocks:
            self._blocks[index] = blocks
        self._local.blocks = blocks

    def begin_turn(self) -> None:
        self._local.blocks = []

    def turn_blocks(self) -> list:
        """Blocks of the turn THIS thread just ran."""
        return list(getattr(self._local, "blocks", []))

    def blocks_at(self, index: int) -> list:
        return list(self._blocks.get(index, []))

    def stamp(self, count: int) -> None:
        """Give every transcript entry below `count` that has no time yet
        the current one. Called right after each versioned operation, and
        before history is served — so an entry written through the
        unversioned routes gets the time it was first seen here."""
        now = self._clock().strftime("%Y-%m-%dT%H:%M:%SZ")
        for index in range(count):
            self._seen.setdefault(index, now)

    def seen_at(self, index: int) -> str | None:
        return self._seen.get(index)

    def set_plan_target(self, index: int, target_folder: str) -> None:
        self._plan_targets[index] = target_folder

    def plan_target_at(self, index: int) -> str | None:
        return self._plan_targets.get(index)
