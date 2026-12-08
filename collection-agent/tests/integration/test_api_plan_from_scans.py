"""030 T058 (US6): move what was just scanned, without a sync — the plan is
built by the server from its own session log and still needs confirmation."""

from tests.fixtures.sectioned import make_sectioned

FROM_SCANS = "/api/chat/v1/plan/from-scans"


def _add(sx, release_id=303):
    scan_id = sx.client.get("/api/scan/v1/search", params={"q": "x"}).json()["scan_id"]
    resp = sx.client.post(
        "/api/scan/v1/add",
        json={"scan_id": scan_id, "release_id": release_id, "confirm_duplicate": True},
    ).json()
    assert resp["status"] == "added"
    instance_id = sx.session.log[-1].instance_id
    sx.discogs.live_instances[instance_id] = (release_id, 1)  # now on Discogs
    return scan_id, instance_id


def test_plan_holds_exactly_the_resolved_adds_and_writes_nothing(settings):
    sx = make_sectioned(settings)
    first, iid1 = _add(sx)
    second, iid2 = _add(sx)
    skipped = sx.client.get("/api/scan/v1/search", params={"q": "x"}).json()["scan_id"]
    sx.client.post("/api/scan/v1/skip", json={"scan_id": skipped, "release_id": None})

    resp = sx.client.post(
        FROM_SCANS,
        json={"scan_ids": [first, second, second, skipped, "made-up"],
              "target_folder_name": "techno"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["not_found"] == [skipped, "made-up"]
    plan = body["pending_plan"]
    assert plan["move_count"] == 2 and len(plan["moves"]) == 2
    assert plan["target_folder_name"] == "Techno" and plan["creates_folder"] is False

    parked = sx.web_chat.agent.session.pending_plan
    assert [(m.instance_id, m.release_id, m.from_folder_id) for m in parked.moves] == [
        (iid1, 303, 1), (iid2, 303, 1),
    ]
    assert sx.discogs.moves == [] and sx.discogs.created_folders == []
    assert sx.chat_llm.requests == []  # no model involved
    assert sx.web_chat.transcript == []  # the proposal writes no entry
    assert sx.client.get("/api/chat/v1/history").json()["pending_plan"]["plan_id"] == plan["plan_id"]


def test_the_request_cannot_inject_what_gets_moved(settings):
    sx = make_sectioned(settings)
    scan_id, instance_id = _add(sx)
    resp = sx.client.post(
        FROM_SCANS,
        json={
            "scan_ids": [scan_id], "target_folder_name": "Techno",
            "instance_ids": [11, 12], "moves": [{"instance_id": 11, "release_id": 101}],
            "release_id": 101, "from_folder_id": 3, "instance_id": 11,
        },
    )
    assert resp.status_code == 200
    parked = sx.web_chat.agent.session.pending_plan
    assert [(m.instance_id, m.release_id, m.from_folder_id) for m in parked.moves] == [
        (instance_id, 303, 1)
    ]


def test_confirm_moves_records_the_snapshot_does_not_know_yet(settings):
    sx = make_sectioned(settings)
    scan_id, instance_id = _add(sx)
    assert instance_id not in {r.instance_id for r in sx.store.load().records}
    marker_before = sx.store.live_write_marker()
    plan = sx.client.post(
        FROM_SCANS, json={"scan_ids": [scan_id], "target_folder_name": "Techno"}
    ).json()["pending_plan"]

    done = sx.client.post("/api/chat/v1/plan/confirm", json={"plan_id": plan["plan_id"]})
    assert done.status_code == 200
    assert [m["result"] for m in done.json()["moves"]] == ["ok"]
    assert sx.discogs.moves == [(1, 303, instance_id, 3)]
    assert sx.store.live_write_marker() != marker_before
    last = sx.client.get("/api/chat/v1/history").json()["entries"][-1]
    assert last["plan_result"] == {"target_folder": "Techno"}


def test_a_record_removed_on_discogs_meanwhile_fails_alone(settings):
    sx = make_sectioned(settings)
    kept, kept_iid = _add(sx)
    gone, gone_iid = _add(sx)
    del sx.discogs.live_instances[gone_iid]
    plan = sx.client.post(
        FROM_SCANS, json={"scan_ids": [kept, gone], "target_folder_name": "Techno"}
    ).json()["pending_plan"]
    moves = sx.client.post(
        "/api/chat/v1/plan/confirm", json={"plan_id": plan["plan_id"]}
    ).json()["moves"]
    assert [m["result"] for m in moves] == ["ok", "failed"]
    assert sx.discogs.moves == [(1, 303, kept_iid, 3)]


def test_folder_rules_are_those_of_propose_moves(settings):
    sx = make_sectioned(settings)
    scan_id, _ = _add(sx)

    unknown = sx.client.post(
        FROM_SCANS, json={"scan_ids": [scan_id], "target_folder_name": "Viaje"}
    )
    assert unknown.status_code == 404
    error = unknown.json()["error"]
    assert error["code"] == "folder_not_found" and "Techno" in error["existing_folders"]

    virtual = sx.client.post(
        FROM_SCANS, json={"scan_ids": [scan_id], "target_folder_name": "all"}
    )
    assert virtual.status_code == 400
    assert virtual.json()["error"]["code"] == "invalid_target_folder"
    assert sx.web_chat.agent.session.pending_plan is None

    new = sx.client.post(
        FROM_SCANS,
        json={"scan_ids": [scan_id], "target_folder_name": "Viaje", "create_if_missing": True},
    ).json()["pending_plan"]
    assert new["creates_folder"] is True and new["target_folder_name"] == "Viaje"
    assert new["target_folder"] == "Viaje (new)"
    assert sx.discogs.created_folders == []  # only at confirmation
    sx.client.post("/api/chat/v1/plan/confirm", json={"plan_id": new["plan_id"]})
    assert sx.discogs.created_folders == ["Viaje"]


def test_refusals(settings):
    sx = make_sectioned(settings)
    none = sx.client.post(
        FROM_SCANS, json={"scan_ids": ["made-up"], "target_folder_name": "Techno"}
    )
    assert none.status_code == 409 and none.json()["error"]["code"] == "no_scans_resolved"
    assert sx.client.post(FROM_SCANS, json={"scan_ids": [], "target_folder_name": "T"}).status_code == 422

    scan_id, _ = _add(sx)
    sx.discogs.get_folders = lambda username: (_ for _ in ()).throw(RuntimeError("down"))
    down = sx.client.post(
        FROM_SCANS, json={"scan_ids": [scan_id], "target_folder_name": "Techno"}
    )
    assert down.status_code == 502 and down.json()["error"]["code"] == "discogs_error"
    assert sx.web_chat.agent.session.pending_plan is None


def test_it_replaces_an_earlier_plan_and_is_voided_like_any_plan(settings):
    from tests.fixtures.sectioned import CHAT_SCRIPT

    sx = make_sectioned(settings, chat_script=[*CHAT_SCRIPT[1:], ("text", "ok")])
    old = sx.client.post("/api/chat/v1/messages", json={"text": "move"}).json()["pending_plan"]
    scan_id, _ = _add(sx)
    new = sx.client.post(
        FROM_SCANS, json={"scan_ids": [scan_id], "target_folder_name": "Techno"}
    ).json()["pending_plan"]
    assert new["plan_id"] != old["plan_id"]
    stale = sx.client.post("/api/chat/v1/plan/confirm", json={"plan_id": old["plan_id"]})
    assert stale.status_code == 409
    # a new message voids it, as for any plan
    sx.client.post("/api/chat/v1/messages", json={"text": "never mind"})
    voided = sx.client.post("/api/chat/v1/plan/confirm", json={"plan_id": new["plan_id"]})
    assert voided.status_code == 409 and sx.discogs.moves == []


def test_busy_while_a_turn_runs(settings):
    sx = make_sectioned(settings)
    scan_id, _ = _add(sx)
    assert sx.web_chat._lock.acquire(blocking=False)
    try:
        busy = sx.client.post(
            FROM_SCANS, json={"scan_ids": [scan_id], "target_folder_name": "Techno"}
        )
    finally:
        sx.web_chat._lock.release()
    assert busy.status_code == 409 and busy.json()["error"]["code"] == "chat_busy"
