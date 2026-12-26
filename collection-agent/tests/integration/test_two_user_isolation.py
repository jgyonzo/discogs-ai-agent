"""029 T022 — two users in one process never see each other's data
(spec US2, FR-009/FR-010, SC-004; contracts/user-context.md §7
invariants 1–2).

Two contexts over distinct fake Discogs accounts. Syncs are REAL
`run_sync` runs through each user's own SyncRunner.
"""

from __future__ import annotations

import json

from collection_agent.models import Completeness
from collection_agent.snapshot.store import SnapshotStore

from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.tenancy import ALICE, BOB, USERNAMES, make_two_users

ALICE_RELEASES = {101, 102, 103, 104}
BOB_RELEASES = {201, 202, 203}
# 031: the reading names the record the fixtures return (it used to name
# another one, which no longer counts as a match)
EVIDENCE = json.dumps({"artist": "Test Artist", "title": "Test Record"})


def _sync(users, user) -> SnapshotStore:
    client = users.client(user)
    assert client.post("/api/sync").status_code == 202
    context = users.context(user)
    context.sync_runner.join(timeout=20)
    return context.store


def _user_files(users, user) -> list[str]:
    root = users.settings.users_dir / user
    return sorted(str(p.relative_to(root)) for p in root.rglob("*") if p.is_file())


def _photo(client):
    return client.post(
        "/api/scan", files={"photo": ("r.jpg", b"fake-jpeg", "image/jpeg")}
    )


def test_each_sync_writes_only_its_owners_snapshot(settings, tmp_path):
    users = make_two_users(settings, tmp_path)

    alice_store = _sync(users, ALICE)
    assert _user_files(users, ALICE) == ["snapshot.json"]
    assert not (users.settings.users_dir / BOB).exists()  # Bob: untouched so far

    bob_store = _sync(users, BOB)

    alice, bob = alice_store.load(), bob_store.load()
    assert alice.meta.username == USERNAMES[ALICE]
    assert bob.meta.username == USERNAMES[BOB]
    assert {r.release_id for r in alice.records} == ALICE_RELEASES
    assert {r.release_id for r in bob.records} == BOB_RELEASES
    assert alice.meta.completeness == bob.meta.completeness == Completeness.COMPLETE
    assert alice_store.path != bob_store.path
    assert alice_store.path.parent == users.settings.users_dir / ALICE
    assert bob_store.path.parent == users.settings.users_dir / BOB

    # each fake account served only its own owner
    assert set(users.fakes[ALICE].release_fetches) == ALICE_RELEASES
    assert set(users.fakes[BOB].release_fetches) == BOB_RELEASES
    # the implicit local user's location was never touched
    assert not users.settings.snapshot_path.exists()
    assert not users.settings.scan_journal_dir.exists()


def test_interrupted_sync_and_resume_touch_only_the_owners_journal(
    settings, tmp_path
):
    users = make_two_users(settings, tmp_path)
    bob_store = _sync(users, BOB)
    bob_before = bob_store.path.read_bytes()

    users.fakes[ALICE]._interrupt_after = 2
    alice_store = _sync(users, ALICE)
    assert alice_store.load().meta.completeness == Completeness.PARTIAL
    assert alice_store.journal_path.exists()
    assert _user_files(users, ALICE) == ["snapshot.json", "snapshot.json.sync.tmp.json"]
    # Bob: no journal appeared, snapshot byte-identical
    assert _user_files(users, BOB) == ["snapshot.json"]
    assert bob_store.path.read_bytes() == bob_before

    users.fakes[ALICE]._interrupt_after = None
    fetched_before = len(users.fakes[ALICE].release_fetches)
    alice_store = _sync(users, ALICE)
    assert alice_store.load().meta.completeness == Completeness.COMPLETE
    # resumed from HER journal: only the two missing releases were fetched
    assert len(users.fakes[ALICE].release_fetches) - fetched_before == 2
    assert not alice_store.journal_path.exists()
    assert bob_store.path.read_bytes() == bob_before
    assert len(users.fakes[BOB].release_fetches) == len(BOB_RELEASES)


def test_interleaved_scans_and_adds_stay_in_their_owners_files(settings, tmp_path):
    users = make_two_users(
        settings, tmp_path, vision={ALICE: [EVIDENCE], BOB: [EVIDENCE]}
    )
    users.fakes[ALICE].search_responses["artist_title"] = payloads.search_page(
        [payloads.search_result(301, title="Test Artist - Test Record (Alice Find)")]
    )
    users.fakes[BOB].search_responses["artist_title"] = payloads.search_page(
        [payloads.search_result(401, title="Test Artist - Test Record (Bob Find)")]
    )
    alice_store, bob_store = _sync(users, ALICE), _sync(users, BOB)
    alice, bob = users.client(ALICE), users.client(BOB)

    # interleaved: A scans, B scans, A adds, B adds
    a_scan = _photo(alice).json()
    b_scan = _photo(bob).json()
    assert [c["release_id"] for c in a_scan["candidates"]] == [301]
    assert [c["release_id"] for c in b_scan["candidates"]] == [401]

    a_add = alice.post(
        "/api/add",
        json={"scan_id": a_scan["scan_id"], "release_id": 301, "confirm_duplicate": False},
    )
    assert a_add.json()["status"] == "added"
    # only the adder's snapshot went stale; only her live-writes marker exists
    assert alice_store.load().meta.completeness == Completeness.STALE
    assert bob_store.load().meta.completeness == Completeness.COMPLETE
    assert alice_store.live_writes_path.exists()
    assert not bob_store.live_writes_path.exists()

    b_add = bob.post(
        "/api/add",
        json={"scan_id": b_scan["scan_id"], "release_id": 401, "confirm_duplicate": False},
    )
    assert b_add.json()["status"] == "added"
    assert bob_store.load().meta.completeness == Completeness.STALE

    # each add went to its owner's ACCOUNT and its owner's TARGET FOLDER
    assert users.fakes[ALICE].adds == [(USERNAMES[ALICE], 1, 301)]
    assert users.fakes[BOB].adds == [(USERNAMES[BOB], 3, 401)]

    # journals: one file per user, in the user's own directory, holding
    # only that user's cycles — even though both sessions started in the
    # same second and therefore share a file NAME
    a_journal = users.context(ALICE).scan_session.journal.path
    b_journal = users.context(BOB).scan_session.journal.path
    assert a_journal.name == b_journal.name
    assert a_journal.parent == users.settings.users_dir / ALICE / "scan-sessions"
    assert b_journal.parent == users.settings.users_dir / BOB / "scan-sessions"
    a_lines = [json.loads(line) for line in a_journal.read_text().splitlines()]
    b_lines = [json.loads(line) for line in b_journal.read_text().splitlines()]
    assert [(l["outcome"], l["release_id"]) for l in a_lines] == [("added", 301)]
    assert [(l["outcome"], l["release_id"]) for l in b_lines] == [("added", 401)]
    assert "Bob Find" not in a_journal.read_text()
    assert "Alice Find" not in b_journal.read_text()

    # nothing leaked into the implicit local user's locations
    assert not users.settings.snapshot_path.exists()
    assert not users.settings.scan_journal_dir.exists()


def test_a_user_without_a_snapshot_never_borrows_anothers(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    _sync(users, ALICE)
    alice, bob = users.client(ALICE), users.client(BOB)

    assert alice.get("/api/health").json()["snapshot"] == "complete"
    assert bob.get("/api/health").json()["snapshot"] == "missing"

    a_status = alice.get("/api/collection/status").json()
    b_status = bob.get("/api/collection/status").json()
    assert a_status["snapshot"] is not None
    assert b_status["snapshot"] is None
    assert bob.get("/api/chat/history").json()["snapshot_state"] == "missing"


def test_the_local_user_is_isolated_from_the_others_too(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    _sync(users, ALICE)
    local_store = _sync(users, "local")

    assert local_store.path == users.settings.snapshot_path
    assert local_store.load().meta.username == USERNAMES["local"]
    assert _user_files(users, ALICE) == ["snapshot.json"]
    assert sorted(p.name for p in users.settings.users_dir.iterdir()) == [ALICE]
