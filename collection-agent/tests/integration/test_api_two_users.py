"""030 T069 (US10, SC-011): the versioned API is per user context — two
users with colliding session and scan ids never see or touch each other."""

import json

from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.tenancy import ALICE, BOB, make_two_users

EVIDENCE = json.dumps({"artist": "A", "title": "T", "barcode": "720642442524"})


def _users(settings, tmp_path):
    chat = {
        ALICE: [("tool", "filter_records", {"criteria": [{"attribute": "artist", "value": "Alex Smoke"}]}), ("text", "alice list")],
        BOB: [("tool", "filter_records", {"criteria": [{"attribute": "artist", "value": "Bob Artist"}]}), ("text", "bob list")],
    }
    users = make_two_users(
        settings, tmp_path, vision={ALICE: [EVIDENCE], BOB: [EVIDENCE]}, chat=chat,
    )
    for user, release in ((ALICE, 9001), (BOB, 9002)):
        users.fakes[user].search_responses["barcode"] = payloads.search_page(
            [payloads.search_result(release)]
        )
    return users


def _sync(users, user):
    from collection_agent.snapshot.sync import run_sync

    ctx = users.context(user)
    run_sync(users.fakes[user], ctx.store, ctx.settings, full=False)


def test_full_v1_cycle_for_two_users_with_colliding_ids(settings, tmp_path):
    users = _users(settings, tmp_path)
    clients = {user: users.client(user) for user in (ALICE, BOB)}
    for user in (ALICE, BOB):
        _sync(users, user)

    me = {u: c.get("/api/platform/v1/me").json() for u, c in clients.items()}
    assert me[ALICE]["user"] == {"id": ALICE, "display_name": "alice_dj", "discogs_username": "alice_dj"}
    assert me[BOB]["user"]["discogs_username"] == "bob_digs"

    scans = {
        u: c.post("/api/scan/v1/scan", files={"photo": ("r.jpg", b"x", "image/jpeg")}).json()
        for u, c in clients.items()
    }
    assert scans[ALICE]["scan_id"] == scans[BOB]["scan_id"]  # same clock ⇒ colliding ids
    scan_id = scans[ALICE]["scan_id"]

    # Bob cannot add what was offered to Alice
    cross = clients[BOB].post(
        "/api/scan/v1/add", json={"scan_id": scan_id, "release_id": 9001, "confirm_duplicate": True}
    )
    assert cross.status_code == 403
    for user, release in ((ALICE, 9001), (BOB, 9002)):
        added = clients[user].post(
            "/api/scan/v1/add",
            json={"scan_id": scan_id, "release_id": release, "confirm_duplicate": True},
        ).json()
        assert added["status"] == "added"
    assert users.fakes[ALICE].adds == [("alice_dj", 1, 9001)]
    assert users.fakes[BOB].adds == [("bob_digs", 3, 9002)]

    # plan from scans: same scan id, each user's own record and folder
    plans = {}
    for user in (ALICE, BOB):
        ctx = users.context(user)
        instance_id = ctx.scan_session.log[-1].instance_id
        users.fakes[user].live_instances[instance_id] = (
            ctx.scan_session.log[-1].release_id, ctx.settings.scan_target_folder_id,
        )
        target = "Techno" if user == ALICE else "Uncategorized"
        plans[user] = clients[user].post(
            "/api/chat/v1/plan/from-scans",
            json={"scan_ids": [scan_id], "target_folder_name": target},
        ).json()["pending_plan"]
    assert plans[ALICE]["plan_id"] != plans[BOB]["plan_id"]
    stolen = clients[BOB].post(
        "/api/chat/v1/plan/confirm", json={"plan_id": plans[ALICE]["plan_id"]}
    )
    assert stolen.status_code == 409
    for user in (ALICE, BOB):
        done = clients[user].post(
            "/api/chat/v1/plan/confirm", json={"plan_id": plans[user]["plan_id"]}
        )
        assert [m["result"] for m in done.json()["moves"]] == ["ok"]
    assert [m[1] for m in users.fakes[ALICE].moves] == [9001]
    assert [(m[0], m[1], m[3]) for m in users.fakes[BOB].moves] == [(3, 9002, 1)]

    # blocks come from each user's own snapshot
    rows = {
        u: c.post("/api/chat/v1/messages", json={"text": "list"}).json()["blocks"][0]["rows"]
        for u, c in clients.items()
    }
    alice_ids = {r["instance_id"] for r in rows[ALICE]}
    bob_ids = {r["instance_id"] for r in rows[BOB]}
    assert bob_ids == {9101, 9102} and alice_ids == {9001, 9004}

    # status, folders target and histories are each user's own
    status = {u: c.get("/api/platform/v1/status").json()["collection"] for u, c in clients.items()}
    assert status[BOB]["record_count"] == 4 and status[BOB]["pending_adds"] == 1
    targets = {
        u: [f["folder_id"] for f in c.get("/api/collection/v1/folders").json()["folders"] if f["is_scan_target"]]
        for u, c in clients.items()
    }
    assert targets == {ALICE: [1], BOB: [3]}
    texts = {
        u: [e["text"] for e in c.get("/api/chat/v1/history").json()["entries"] if e["kind"] == "assistant"]
        for u, c in clients.items()
    }
    assert texts == {ALICE: ["alice list"], BOB: ["bob list"]}

    # nothing landed in the implicit local user's files
    assert not settings.snapshot_path.exists()
    assert not settings.scan_journal_dir.exists()
