"""029 T023 — session state and write gates are per user (spec US2,
FR-012, SC-004; contracts/user-context.md §7 invariants 2 and 4).

A cross-user attempt must be indistinguishable from an unknown candidate
or an unknown plan. Both sessions here start in the same second, so their
session ids and scan ids COLLIDE on purpose: isolation must not depend on
ids being distinct.
"""

from __future__ import annotations

import json

from tests.conftest import make_record, make_snapshot
from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.tenancy import ALICE, BOB, USERNAMES, make_two_users

# 031: the reading names the record the fixtures return (it used to name
# another one, which no longer counts as a match)
EVIDENCE = json.dumps({"artist": "Test Artist", "title": "Test Record"})
PROPOSE = [
    ("tool", "filter_records", {"criteria": [{"attribute": "artist", "value": "Test Artist"}]}),
    ("tool", "propose_moves", {"use_last_listing": True, "target_folder_name": "Techno"}),
    ("text", "I prepared a plan — confirm in the app."),
]


def _photo(client):
    return client.post(
        "/api/scan", files={"photo": ("r.jpg", b"fake-jpeg", "image/jpeg")}
    )


def _add(client, scan_id, release_id, confirm=False):
    return client.post(
        "/api/add",
        json={"scan_id": scan_id, "release_id": release_id, "confirm_duplicate": confirm},
    )


def _seed_for_moves(users, user, first_instance):
    """A complete snapshot with two movable records + matching live state."""
    context = users.context(user)
    context.store.save(
        make_snapshot(
            [
                make_record(first_instance, release_id=101, title="Alpha EP"),
                make_record(first_instance + 1, release_id=102, title="Beta LP"),
            ],
            username=USERNAMES[user],
        )
    )
    users.fakes[user].live_instances = {
        first_instance: (101, 1),
        first_instance + 1: (102, 1),
    }


def test_a_candidate_served_to_one_user_is_unknown_to_the_other(settings, tmp_path):
    users = make_two_users(settings, tmp_path, vision={ALICE: [EVIDENCE]})
    users.fakes[ALICE].search_responses["artist_title"] = payloads.search_page(
        [payloads.search_result(301)]
    )
    alice, bob = users.client(ALICE), users.client(BOB)
    scan_id = _photo(alice).json()["scan_id"]

    refused = _add(bob, scan_id, 301)
    assert refused.status_code == 403
    assert refused.json()["error"]["code"] == "unknown_candidate"
    assert users.fakes[BOB].adds == [] and users.fakes[ALICE].adds == []
    # byte-identical to the refusal of a release nobody was ever served
    never_served = _add(bob, scan_id, 999999)
    assert refused.json() == never_served.json()

    # Alice's own gate is unaffected
    assert _add(alice, scan_id, 301).json()["status"] == "added"
    assert users.fakes[ALICE].adds == [(USERNAMES[ALICE], 1, 301)]
    assert users.fakes[BOB].adds == []


def test_scan_ids_collide_but_cycles_do_not(settings, tmp_path):
    users = make_two_users(
        settings, tmp_path, vision={ALICE: [EVIDENCE], BOB: [EVIDENCE]}
    )
    users.fakes[ALICE].search_responses["artist_title"] = payloads.search_page(
        [payloads.search_result(301, master_id=5001)]
    )
    users.fakes[BOB].search_responses["artist_title"] = payloads.search_page(
        [payloads.search_result(401, master_id=6001)]
    )
    users.fakes[ALICE].versions_responses[5001] = payloads.versions_page(
        [payloads.version_item(311)]
    )
    alice, bob = users.client(ALICE), users.client(BOB)

    a_scan_id = _photo(alice).json()["scan_id"]

    # Bob has no cycle at all: Alice's scan id is an unknown cycle for him
    unknown_cycle = bob.get(
        "/api/master-versions", params={"scan_id": a_scan_id, "master_id": 5001}
    )
    assert unknown_cycle.status_code == 409
    assert unknown_cycle.json()["error"]["code"] == "superseded"

    b_scan_id = _photo(bob).json()["scan_id"]
    assert b_scan_id == a_scan_id  # same second, same sequence number

    # same scan id, but it is BOB's cycle: Alice's master is not in it
    foreign_master = bob.get(
        "/api/master-versions", params={"scan_id": b_scan_id, "master_id": 5001}
    )
    assert foreign_master.status_code == 403
    assert foreign_master.json()["error"]["code"] == "unknown_master"
    assert users.fakes[BOB].versions_calls == []

    # Alice's cycle survived Bob's scan and still serves her master
    own = alice.get(
        "/api/master-versions", params={"scan_id": a_scan_id, "master_id": 5001}
    )
    assert own.status_code == 200
    assert [c["release_id"] for c in own.json()["candidates"]] == [311]
    # and the pressing registered for Alice is still unknown to Bob
    assert _add(bob, b_scan_id, 311).json()["error"]["code"] == "unknown_candidate"


def test_another_users_plan_id_is_an_unknown_plan(settings, tmp_path):
    users = make_two_users(settings, tmp_path, chat={ALICE: list(PROPOSE)})
    _seed_for_moves(users, ALICE, 11)
    _seed_for_moves(users, BOB, 21)
    alice, bob = users.client(ALICE), users.client(BOB)

    plan = alice.post("/api/chat", json={"text": "move them to Techno"}).json()[
        "pending_plan"
    ]
    assert plan["move_count"] == 2

    for action in ("confirm", "cancel"):
        refused = bob.post(f"/api/chat/plan/{action}", json={"plan_id": plan["plan_id"]})
        assert refused.status_code == 409
        assert refused.json()["error"]["code"] == "no_pending_plan"
        # exactly what an id that never existed gets
        assert refused.json() == bob.post(
            f"/api/chat/plan/{action}", json={"plan_id": "never-existed"}
        ).json()
    assert users.fakes[ALICE].moves == [] and users.fakes[BOB].moves == []

    # Alice's plan survived Bob's attempts and executes on HER account only
    done = alice.post("/api/chat/plan/confirm", json={"plan_id": plan["plan_id"]})
    assert done.status_code == 200
    assert [m["result"] for m in done.json()["moves"]] == ["ok", "ok"]
    assert [(m[2], m[3]) for m in users.fakes[ALICE].moves] == [(11, 3), (12, 3)]
    assert users.fakes[BOB].moves == []
    assert {r.folder_id for r in users.context(ALICE).store.load().records} == {3}
    assert {r.folder_id for r in users.context(BOB).store.load().records} == {1}


def test_another_users_plan_id_does_not_disturb_ones_own_pending_plan(
    settings, tmp_path
):
    users = make_two_users(
        settings, tmp_path, chat={ALICE: list(PROPOSE), BOB: list(PROPOSE)}
    )
    _seed_for_moves(users, ALICE, 11)
    _seed_for_moves(users, BOB, 21)
    alice, bob = users.client(ALICE), users.client(BOB)

    a_plan = alice.post("/api/chat", json={"text": "move them"}).json()["pending_plan"]
    b_plan = bob.post("/api/chat", json={"text": "move them"}).json()["pending_plan"]
    assert a_plan["plan_id"] != b_plan["plan_id"]

    crossed = bob.post("/api/chat/plan/confirm", json={"plan_id": a_plan["plan_id"]})
    assert crossed.status_code == 409
    assert crossed.json()["error"]["code"] == "plan_mismatch"
    assert users.fakes[ALICE].moves == [] and users.fakes[BOB].moves == []

    # both plans are still pending and each executes for its own user
    assert bob.post(
        "/api/chat/plan/confirm", json={"plan_id": b_plan["plan_id"]}
    ).status_code == 200
    assert [(m[2], m[3]) for m in users.fakes[BOB].moves] == [(21, 3), (22, 3)]
    assert users.fakes[ALICE].moves == []
    assert alice.post(
        "/api/chat/plan/cancel", json={"plan_id": a_plan["plan_id"]}
    ).json() == {"status": "cancelled"}


def test_histories_and_session_logs_are_per_user(settings, tmp_path):
    users = make_two_users(
        settings,
        tmp_path,
        vision={ALICE: [EVIDENCE]},
        chat={ALICE: [("text", "Alice's answer")], BOB: [("text", "Bob's answer")]},
    )
    for user in (ALICE, BOB):
        users.context(user).store.save(
            make_snapshot([make_record(1, release_id=101)], username=USERNAMES[user])
        )
    users.fakes[ALICE].search_responses["artist_title"] = payloads.search_page(
        [payloads.search_result(301)]
    )
    alice, bob = users.client(ALICE), users.client(BOB)

    alice.post("/api/chat", json={"text": "alice asks"})
    bob.post("/api/chat", json={"text": "bob asks"})
    scan_id = _photo(alice).json()["scan_id"]
    alice.post("/api/skip", json={"scan_id": scan_id, "release_id": None})

    a_history = alice.get("/api/chat/history").json()["entries"]
    b_history = bob.get("/api/chat/history").json()["entries"]
    assert [e["text"] for e in a_history] == ["alice asks", "Alice's answer"]
    assert [e["text"] for e in b_history] == ["bob asks", "Bob's answer"]

    assert len(alice.get("/api/session").json()["entries"]) == 1
    assert bob.get("/api/session").json()["entries"] == []

    # each LLM stub saw only its own user's conversation
    assert "bob asks" not in json.dumps(users.llms[ALICE].requests, default=str)
    assert "alice asks" not in json.dumps(users.llms[BOB].requests, default=str)


def test_duplicate_badges_and_collection_links_reflect_only_the_caller(
    settings, tmp_path
):
    users = make_two_users(
        settings, tmp_path, vision={ALICE: [EVIDENCE, EVIDENCE], BOB: [EVIDENCE]}
    )
    # Alice owns release 101; Bob's complete snapshot does not
    users.context(ALICE).store.save(
        make_snapshot([make_record(1, release_id=101)], username=USERNAMES[ALICE])
    )
    users.context(BOB).store.save(
        make_snapshot([make_record(2, release_id=202)], username=USERNAMES[BOB])
    )
    for user in (ALICE, BOB):
        users.fakes[user].search_responses["artist_title"] = payloads.search_page(
            [payloads.search_result(101), payloads.search_result(303)]
        )
    alice, bob = users.client(ALICE), users.client(BOB)

    a_dups = {c["release_id"]: c["duplicate"] for c in _photo(alice).json()["candidates"]}
    b_scan = _photo(bob).json()
    b_dups = {c["release_id"]: c["duplicate"] for c in b_scan["candidates"]}
    assert a_dups[101]["state"] == "in_collection" and a_dups[101]["copies"] == 1
    assert b_dups[101]["state"] == "not_in_collection"

    # Bob adds 303: a session add for Bob only
    assert _add(bob, b_scan["scan_id"], 303).json()["status"] == "added"
    a_again = {c["release_id"]: c["duplicate"] for c in _photo(alice).json()["candidates"]}
    assert a_again[303]["added_this_session"] is False
    assert a_again[303]["state"] == "not_in_collection"

    a_url = alice.get("/api/collection/status").json()["collection_url"]
    b_url = bob.get("/api/collection/status").json()["collection_url"]
    assert f"/user/{USERNAMES[ALICE]}/" in a_url
    assert f"/user/{USERNAMES[BOB]}/" in b_url
