"""029 T025 — occupancy rules are per user (spec US3, FR-011, SC-005;
contracts/user-context.md §7 invariant 3).

One chat turn at a time, a new scan superseding the one in flight, at most
one running sync: each rule protects a user from THEMSELVES and must never
fire because of somebody else.
"""

from __future__ import annotations

import json
import threading
from types import SimpleNamespace

from collection_agent.models import Completeness

from tests.conftest import make_record, make_snapshot
from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.tenancy import ALICE, BOB, USERNAMES, DualStubLLM, make_two_users

# 031: the reading names the record the fixtures return (it used to name
# another one, which no longer counts as a match)
EVIDENCE = json.dumps({"artist": "Test Artist", "title": "Test Record"})
WAIT = 10


class HoldLLM:
    """Wraps a stub LLM; a call of the held kind signals `reached` and
    blocks until `release` — an LLM call that is still in flight."""

    def __init__(self, inner: DualStubLLM, hold: str):
        self.inner = inner
        self.hold = hold  # "chat" | "vision"
        self.reached = threading.Event()
        self.release = threading.Event()
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        kind = "vision" if "response_format" in kwargs else "chat"
        if kind == self.hold:
            self.reached.set()
            assert self.release.wait(WAIT), "held LLM call was never released"
        return self.inner._create(**kwargs)


def _photo(client):
    return client.post(
        "/api/scan", files={"photo": ("r.jpg", b"fake-jpeg", "image/jpeg")}
    )


def _in_thread(fn):
    box: dict = {}

    def run():
        box["resp"] = fn()

    thread = threading.Thread(target=run)
    thread.start()
    return thread, box


def _seed(users, *who):
    for user in who:
        users.context(user).store.save(
            make_snapshot([make_record(1, release_id=101)], username=USERNAMES[user])
        )
        users.fakes[user].search_responses["artist_title"] = payloads.search_page(
            [payloads.search_result(301)]
        )


def test_one_users_in_flight_turn_does_not_make_another_busy(settings, tmp_path):
    users = make_two_users(
        settings,
        tmp_path,
        chat={ALICE: [("text", "slow answer")], BOB: [("text", "quick answer")]},
    )
    held = users.llms[ALICE] = HoldLLM(users.llms[ALICE], hold="chat")
    _seed(users, ALICE, BOB)
    alice, bob = users.client(ALICE), users.client(BOB)

    thread, box = _in_thread(lambda: alice.post("/api/chat", json={"text": "slow"}))
    assert held.reached.wait(WAIT)
    try:
        b_resp = bob.post("/api/chat", json={"text": "quick"})
        assert b_resp.status_code == 200
        assert b_resp.json()["reply"] == "quick answer"

        again = alice.post("/api/chat", json={"text": "second message"})
        assert again.status_code == 409
        assert again.json()["error"]["code"] == "chat_busy"
    finally:
        held.release.set()
        thread.join(timeout=WAIT)
    assert box["resp"].status_code == 200
    assert box["resp"].json()["reply"] == "slow answer"


def test_one_users_new_scan_does_not_supersede_anothers_identification(
    settings, tmp_path
):
    users = make_two_users(
        settings, tmp_path, vision={ALICE: [EVIDENCE, EVIDENCE], BOB: [EVIDENCE]}
    )
    held = users.llms[BOB] = HoldLLM(users.llms[BOB], hold="vision")
    _seed(users, ALICE, BOB)
    alice, bob = users.client(ALICE), users.client(BOB)

    thread, box = _in_thread(lambda: _photo(bob))
    assert held.reached.wait(WAIT)
    try:
        first = _photo(alice)
        second = _photo(alice)  # supersedes ALICE's first cycle only
        assert first.status_code == second.status_code == 200
    finally:
        held.release.set()
        thread.join(timeout=WAIT)

    # Bob's identification completed normally — not 409 superseded
    assert box["resp"].status_code == 200
    assert [c["release_id"] for c in box["resp"].json()["candidates"]] == [301]
    # Bob's session has no auto-closed cycle; his candidate is still addable
    assert bob.get("/api/session").json()["entries"] == []
    added = bob.post(
        "/api/add",
        json={
            "scan_id": box["resp"].json()["scan_id"],
            "release_id": 301,
            "confirm_duplicate": False,
        },
    )
    assert added.json()["status"] == "added"

    # Alice's own first cycle WAS auto-closed by her second scan
    a_entries = alice.get("/api/session").json()["entries"]
    assert [e["outcome"] for e in a_entries] == ["skipped"]
    assert a_entries[0]["scan_id"] == first.json()["scan_id"]
    assert "superseded by a new scan" in a_entries[0]["detail"]


def _blocking_sync(block_for_path, reached, release):
    def run_sync_fn(client, store, settings, **kwargs):
        if store.path == block_for_path:
            reached.set()
            assert release.wait(WAIT), "held sync was never released"
        return SimpleNamespace(completeness=Completeness.COMPLETE)

    return run_sync_fn


def test_one_users_running_sync_does_not_block_anothers(settings, tmp_path):
    reached, release = threading.Event(), threading.Event()
    alice_path = (tmp_path / "users").resolve() / ALICE / "snapshot.json"
    users = make_two_users(
        settings, tmp_path, run_sync_fn=_blocking_sync(alice_path, reached, release)
    )
    assert users.context(ALICE).store.path == alice_path
    alice, bob = users.client(ALICE), users.client(BOB)

    assert alice.post("/api/sync").status_code == 202
    assert reached.wait(WAIT)
    try:
        assert bob.post("/api/sync").status_code == 202
        users.context(BOB).sync_runner.join(timeout=WAIT)
        assert bob.get("/api/collection/status").json()["sync"]["state"] == "complete"
        assert alice.get("/api/collection/status").json()["sync"]["state"] == "running"

        again = alice.post("/api/sync")
        assert again.status_code == 409
        assert again.json()["error"]["code"] == "sync_already_running"
        # Bob, whose sync finished, may start another
        assert bob.post("/api/sync").status_code == 202
    finally:
        release.set()
        users.context(ALICE).sync_runner.join(timeout=WAIT)
        users.context(BOB).sync_runner.join(timeout=WAIT)
    assert alice.get("/api/collection/status").json()["sync"]["state"] == "complete"


def test_a_user_completes_a_full_cycle_while_anothers_turn_scan_and_sync_are_held(
    settings, tmp_path
):
    """SC-005: Alice has a chat turn AND a sync in flight; Bob runs scan →
    add → chat → sync with no busy / superseded / already-running refusal."""
    reached, release = threading.Event(), threading.Event()
    alice_path = (tmp_path / "users").resolve() / ALICE / "snapshot.json"
    users = make_two_users(
        settings,
        tmp_path,
        vision={BOB: [EVIDENCE]},
        chat={ALICE: [("text", "slow answer")], BOB: [("text", "bob answer")]},
        run_sync_fn=_blocking_sync(alice_path, reached, release),
    )
    held = users.llms[ALICE] = HoldLLM(users.llms[ALICE], hold="chat")
    _seed(users, ALICE, BOB)
    alice, bob = users.client(ALICE), users.client(BOB)

    thread, box = _in_thread(lambda: alice.post("/api/chat", json={"text": "slow"}))
    assert held.reached.wait(WAIT)
    assert alice.post("/api/sync").status_code == 202
    assert reached.wait(WAIT)
    try:
        scan = _photo(bob)
        assert scan.status_code == 200
        add = bob.post(
            "/api/add",
            json={
                "scan_id": scan.json()["scan_id"],
                "release_id": 301,
                "confirm_duplicate": False,
            },
        )
        assert add.json()["status"] == "added"
        chat = bob.post("/api/chat", json={"text": "hello"})
        assert chat.status_code == 200 and chat.json()["reply"] == "bob answer"
        assert bob.post("/api/sync").status_code == 202
        users.context(BOB).sync_runner.join(timeout=WAIT)
        assert bob.get("/api/collection/status").json()["sync"]["state"] == "complete"
    finally:
        held.release.set()
        release.set()
        thread.join(timeout=WAIT)
        users.context(ALICE).sync_runner.join(timeout=WAIT)
    assert box["resp"].status_code == 200
    assert users.fakes[BOB].adds == [(USERNAMES[BOB], 3, 301)]
    assert users.fakes[ALICE].adds == []
