"""030 T064 (US7): collection v1 — status and sync verbatim, folders live."""

from tests.fixtures.sectioned import make_sectioned


def test_status_and_sync_are_the_existing_answers(settings):
    sx = make_sectioned(settings)
    assert sx.client.get("/api/collection/v1/status").json() == sx.client.get(
        "/api/collection/status"
    ).json()
    started = sx.client.post("/api/collection/v1/sync")
    assert started.status_code == 202 and started.json() == {"status": "started"}
    sx.runner.join(timeout=10)
    body = sx.client.get("/api/collection/v1/status").json()
    assert body["sync"]["state"] == "complete"
    assert body["collection_url"].endswith("/user/test_user/collection")


def test_folders_is_a_live_read_without_the_virtual_folder(settings):
    sx = make_sectioned(settings, scan_folder_id=3)
    sx.discogs.extra_folders.append({"id": 77, "name": "viaje", "count": 4})
    body = sx.client.get("/api/collection/v1/folders").json()
    assert 0 not in [f["folder_id"] for f in body["folders"]]
    by_id = {f["folder_id"]: f for f in body["folders"]}
    assert by_id[77] == {"folder_id": 77, "name": "viaje", "count": 4, "is_scan_target": False}
    assert by_id[3]["is_scan_target"] is True and by_id[1]["is_scan_target"] is False
    assert [f["is_scan_target"] for f in body["folders"]].count(True) == 1


def test_folders_failure_is_a_typed_502(settings):
    sx = make_sectioned(settings)
    sx.discogs.get_folders = lambda username: (_ for _ in ()).throw(RuntimeError("down"))
    resp = sx.client.get("/api/collection/v1/folders")
    assert resp.status_code == 502 and resp.json()["error"]["code"] == "discogs_error"
