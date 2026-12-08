"""030 T030 (US11-2, SC-004): the versioned routes and the existing ones
are two views of one state — on ONE app."""

import threading

from tests.fixtures.sectioned import make_sectioned, post_photo


def test_a_scan_through_one_family_supersedes_the_others_cycle(settings):
    sx = make_sectioned(settings)
    legacy = post_photo(sx.client, "/api/scan").json()["scan_id"]
    v1 = post_photo(sx.client, "/api/scan/v1/scan").json()["scan_id"]
    # the legacy cycle was auto-closed by the v1 scan
    resp = sx.client.get(
        "/api/master-versions", params={"scan_id": legacy, "master_id": 5001}
    )
    assert resp.status_code == 409 and resp.json()["error"]["code"] == "superseded"
    # and the other way round
    post_photo(sx.client, "/api/scan")
    resp = sx.client.get(
        "/api/scan/v1/master-versions", params={"scan_id": v1, "master_id": 5001}
    )
    assert resp.status_code == 409 and resp.json()["error"]["code"] == "superseded"
    assert [line["outcome"] for line in sx.journal_lines()] == ["skipped", "skipped"]


def test_a_candidate_offered_by_v1_is_addable_through_legacy_and_back(settings):
    sx = make_sectioned(settings)
    scan_id = sx.client.get("/api/scan/v1/search", params={"q": "x"}).json()["scan_id"]
    add = sx.client.post(
        "/api/add", json={"scan_id": scan_id, "release_id": 303, "confirm_duplicate": False}
    )
    assert add.status_code == 200 and add.json()["status"] == "added"

    scan_id = sx.client.get("/api/search", params={"q": "x"}).json()["scan_id"]
    add = sx.client.post(
        "/api/scan/v1/add",
        json={"scan_id": scan_id, "release_id": 303, "confirm_duplicate": True},
    )
    assert add.json()["status"] == "added"
    # one session log, seen identically from both
    assert sx.client.get("/api/session").json() == sx.client.get("/api/scan/v1/session").json()
    assert len(sx.discogs.adds) == 2


def test_a_turn_through_v1_makes_legacy_busy_and_shares_the_transcript(settings):
    sx = make_sectioned(settings, chat_script=[("text", "first"), ("text", "second")])
    entered, release = threading.Event(), threading.Event()
    original = sx.chat_llm._create

    def slow(**kwargs):
        entered.set()
        release.wait(timeout=10)
        return original(**kwargs)

    sx.chat_llm.chat.completions.create = slow
    result = {}
    worker = threading.Thread(
        target=lambda: result.setdefault(
            "v1", sx.client.post("/api/chat/v1/messages", json={"text": "hola"})
        )
    )
    worker.start()
    assert entered.wait(timeout=10)
    busy = sx.client.post("/api/chat", json={"text": "hi"})
    assert busy.status_code == 409 and busy.json()["error"]["code"] == "chat_busy"
    release.set()
    worker.join(timeout=10)
    assert result["v1"].json()["reply"] == "first"

    sx.chat_llm.chat.completions.create = original
    assert sx.client.post("/api/chat", json={"text": "again"}).json()["reply"] == "second"
    legacy = sx.client.get("/api/chat/history").json()["entries"]
    v1 = sx.client.get("/api/chat/v1/history").json()["entries"]
    assert [e["text"] for e in legacy] == [e["text"] for e in v1] == [
        "hola", "first", "again", "second",
    ]


def test_a_plan_proposed_through_legacy_is_confirmed_through_v1(settings):
    from tests.fixtures.sectioned import CHAT_SCRIPT

    sx = make_sectioned(settings, chat_script=CHAT_SCRIPT[1:])
    plan = sx.client.post("/api/chat", json={"text": "move them"}).json()["pending_plan"]
    seen = sx.client.get("/api/chat/v1/history").json()["pending_plan"]
    assert seen["plan_id"] == plan["plan_id"]
    assert seen["target_folder_name"] == "Techno" and seen["creates_folder"] is False
    done = sx.client.post("/api/chat/v1/plan/confirm", json={"plan_id": plan["plan_id"]})
    assert done.status_code == 200
    assert [m["result"] for m in done.json()["moves"]] == ["ok", "ok"]
    gone = sx.client.post("/api/chat/plan/confirm", json={"plan_id": plan["plan_id"]})
    assert gone.status_code == 409


def test_a_sync_started_through_legacy_is_running_for_v1(settings):
    gate = threading.Event()

    def held(*_a, **_k):
        gate.wait(timeout=10)
        from tests.fixtures.sectioned import run_sync_stub

        return run_sync_stub()

    sx = make_sectioned(settings, run_sync_fn=held)
    assert sx.client.post("/api/sync").status_code == 202
    again = sx.client.post("/api/collection/v1/sync")
    assert again.status_code == 409
    assert again.json()["error"]["code"] == "sync_already_running"
    assert sx.client.get("/api/platform/v1/status").json()["sync"]["state"] == "running"
    gate.set()
    sx.runner.join(timeout=10)
    assert sx.client.get("/api/collection/v1/status").json() == sx.client.get(
        "/api/collection/status"
    ).json()
