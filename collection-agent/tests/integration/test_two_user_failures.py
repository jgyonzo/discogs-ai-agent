"""029 T026 — a failure belongs to one user (spec US3, FR-013/FR-014,
SC-006; contracts/user-context.md §5 and §7 invariant 5).

Whatever goes wrong for Alice surfaces as Alice's typed error; Bob keeps
working and the registry keeps serving.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from collection_agent.discogs.client import DiscogsAuthError, DiscogsError
from collection_agent.models import Completeness
from collection_agent.tenancy.context import UserActivationError

from tests.conftest import make_record, make_snapshot
from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.fake_client import FakeDiscogsClient
from tests.fixtures.tenancy import ALICE, BOB, USERNAMES, make_two_users

# 031: the reading names the record the fixtures return (it used to name
# another one, which no longer counts as a match)
EVIDENCE = json.dumps({"artist": "Test Artist", "title": "Test Record"})


class RejectedAccount(FakeDiscogsClient):
    """A Discogs account whose credential is rejected until `healed`."""

    healed = False

    def get_identity(self):
        if not self.healed:
            raise DiscogsAuthError("Discogs rejected the token (401).")
        return super().get_identity()


def _photo(client):
    return client.post(
        "/api/scan", files={"photo": ("r.jpg", b"fake-jpeg", "image/jpeg")}
    )


def _seed(users, *who):
    for user in who:
        users.context(user).store.save(
            make_snapshot([make_record(1, release_id=101)], username=USERNAMES[user])
        )
        users.fakes[user].search_responses["artist_title"] = payloads.search_page(
            [payloads.search_result(301)]
        )


def _bob_full_cycle(users):
    """scan → add → chat → sync, all succeeding, for Bob."""
    bob = users.client(BOB)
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
    assert chat.status_code == 200
    assert bob.post("/api/sync").status_code == 202
    users.context(BOB).sync_runner.join(timeout=10)
    assert bob.get("/api/collection/status").json()["sync"]["state"] == "complete"
    return bob


def _ok_sync(*_a, **_k):
    return SimpleNamespace(completeness=Completeness.COMPLETE)


def test_rejected_credential_is_one_users_error(settings, tmp_path):
    rejected = RejectedAccount(username=USERNAMES[ALICE])
    users = make_two_users(
        settings,
        tmp_path,
        fakes={ALICE: rejected},
        vision={BOB: [EVIDENCE]},
        chat={BOB: [("text", "hi bob")]},
        run_sync_fn=_ok_sync,
    )
    _seed(users, BOB)
    bob_context = users.context(BOB)

    with pytest.raises(DiscogsAuthError):
        users.context(ALICE).web_app()
    with pytest.raises(DiscogsAuthError):
        users.client(ALICE)  # still failing, still typed, still not cached

    _bob_full_cycle(users)
    assert users.registry.get(BOB) is bob_context  # the registry kept serving
    assert not (users.settings.users_dir / ALICE).exists()

    # Alice reconnects her account: the very next attempt works
    rejected.healed = True
    alice = users.client(ALICE)
    assert alice.get("/api/health").status_code == 200


def test_missing_target_folder_is_one_users_error_and_nothing_is_added(
    settings, tmp_path
):
    users = make_two_users(
        settings,
        tmp_path,
        target_folders={ALICE: 99},
        vision={ALICE: [EVIDENCE], BOB: [EVIDENCE]},
        chat={BOB: [("text", "hi bob")]},
        run_sync_fn=_ok_sync,
    )
    _seed(users, BOB)

    with pytest.raises(UserActivationError) as excinfo:
        users.client(ALICE)
    assert excinfo.value.code == "scan_folder_missing"
    assert excinfo.value.folders == {0: "All", 1: "Uncategorized", 3: "Techno"}
    alice_context = users.context(ALICE)
    assert not alice_context.is_active
    assert alice_context.scan_session is None  # no app, so no add is possible
    assert users.fakes[ALICE].adds == []

    _bob_full_cycle(users)

    # the folder is created on Discogs: Alice activates and adds INTO it
    users.fakes[ALICE].extra_folders.append({"id": 99, "name": "New Arrivals"})
    users.fakes[ALICE].search_responses["artist_title"] = payloads.search_page(
        [payloads.search_result(301)]
    )
    alice = users.client(ALICE)
    scan = _photo(alice)
    alice.post(
        "/api/add",
        json={
            "scan_id": scan.json()["scan_id"],
            "release_id": 301,
            "confirm_duplicate": False,
        },
    )
    assert users.fakes[ALICE].adds == [(USERNAMES[ALICE], 99, 301)]


class RaisesOnce:
    """An LLM whose first chat call fails, then behaves."""

    def __init__(self, inner):
        self.inner = inner
        self.failed = False
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        if not self.failed:
            self.failed = True
            raise RuntimeError("provider exploded")
        return self.inner._create(**kwargs)


def test_llm_failure_mid_turn_is_one_users_error(settings, tmp_path):
    users = make_two_users(
        settings,
        tmp_path,
        chat={ALICE: [("text", "recovered")], BOB: [("text", "hi bob")]},
    )
    users.llms[ALICE] = RaisesOnce(users.llms[ALICE])
    _seed(users, ALICE, BOB)
    alice, bob = users.client(ALICE), users.client(BOB)

    failed = alice.post("/api/chat", json={"text": "first"})
    assert failed.status_code == 502
    assert failed.json()["error"]["code"] == "chat_error"

    ok = bob.post("/api/chat", json={"text": "hello"})
    assert ok.status_code == 200 and ok.json()["reply"] == "hi bob"
    assert [e["kind"] for e in bob.get("/api/chat/history").json()["entries"]] == [
        "user",
        "assistant",
    ]

    # Alice's session survived its own failure (028's rewind), untouched by Bob
    again = alice.post("/api/chat", json={"text": "second"})
    assert again.status_code == 200 and again.json()["reply"] == "recovered"


def test_discogs_add_failure_is_journaled_for_its_owner_only(settings, tmp_path):
    users = make_two_users(
        settings, tmp_path, vision={ALICE: [EVIDENCE], BOB: [EVIDENCE]}
    )
    _seed(users, ALICE, BOB)
    users.fakes[ALICE].add_failures[301] = DiscogsError("Discogs said no")
    alice, bob = users.client(ALICE), users.client(BOB)

    a_scan, b_scan = _photo(alice).json(), _photo(bob).json()
    a_add = alice.post(
        "/api/add",
        json={"scan_id": a_scan["scan_id"], "release_id": 301, "confirm_duplicate": False},
    )
    b_add = bob.post(
        "/api/add",
        json={"scan_id": b_scan["scan_id"], "release_id": 301, "confirm_duplicate": False},
    )
    assert a_add.json()["status"] == "failed"
    assert b_add.json()["status"] == "added"

    a_log = alice.get("/api/session").json()["entries"]
    b_log = bob.get("/api/session").json()["entries"]
    assert [e["outcome"] for e in a_log] == ["failed"]
    assert [e["outcome"] for e in b_log] == ["added"]
    a_journal = users.context(ALICE).scan_session.journal.path.read_text()
    b_journal = users.context(BOB).scan_session.journal.path.read_text()
    assert "Discogs said no" in a_journal and "Discogs said no" not in b_journal
    # a failed add is not a live write: Alice's snapshot is still complete
    assert users.context(ALICE).store.load().meta.completeness == Completeness.COMPLETE
    assert users.context(BOB).store.load().meta.completeness == Completeness.STALE


def test_sync_failure_is_one_users_status(settings, tmp_path):
    alice_path = (tmp_path / "users").resolve() / ALICE / "snapshot.json"

    def run_sync_fn(client, store, settings, **kwargs):
        if store.path == alice_path:
            raise RuntimeError("Discogs unreachable for this user")
        return SimpleNamespace(completeness=Completeness.COMPLETE)

    users = make_two_users(settings, tmp_path, run_sync_fn=run_sync_fn)
    alice, bob = users.client(ALICE), users.client(BOB)

    assert alice.post("/api/sync").status_code == 202
    assert bob.post("/api/sync").status_code == 202
    users.context(ALICE).sync_runner.join(timeout=10)
    users.context(BOB).sync_runner.join(timeout=10)

    a_sync = alice.get("/api/collection/status").json()["sync"]
    b_sync = bob.get("/api/collection/status").json()["sync"]
    assert a_sync["state"] == "failed"
    assert "unreachable" in a_sync["error"]
    assert b_sync["state"] == "complete" and b_sync["error"] is None
