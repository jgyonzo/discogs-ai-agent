"""030 T033 (US1): scan v1 = the existing scan behavior at versioned
addresses, plus the gated skip (research R4)."""

from tests.fixtures.sectioned import (
    LEGACY,
    V1,
    drive_cycle,
    make_sectioned,
    post_photo,
    twin_settings,
)

SCAN_STEPS = [
    "scan", "versions", "versions_unknown", "add_dup_refused", "add",
    "add_not_offered", "search", "skip", "session",
]


def test_each_v1_scan_route_answers_exactly_like_its_twin(settings, tmp_path):
    a, b = twin_settings(settings, tmp_path)
    from tests.fixtures.sectioned import CHAT_SCRIPT

    legacy = drive_cycle(make_sectioned(a, chat_script=CHAT_SCRIPT), LEGACY)
    v1 = drive_cycle(make_sectioned(b, chat_script=CHAT_SCRIPT), V1)
    by_step_legacy = {step: (status, body) for step, status, body in legacy}
    by_step_v1 = {step: (status, body) for step, status, body in v1}
    for step in SCAN_STEPS:
        assert by_step_v1[step] == by_step_legacy[step], step
    assert by_step_v1["add_dup_refused"][1]["status"] == "needs_duplicate_confirmation"
    assert by_step_v1["add_not_offered"][0] == 403
    assert by_step_v1["versions_unknown"][1]["error"]["code"] == "unknown_master"


def test_no_candidates_and_upload_refusals_match(settings, tmp_path):
    a, b = twin_settings(settings, tmp_path)
    for s, path in ((a, "/api/scan"), (b, "/api/scan/v1/scan")):
        sx = make_sectioned(s, search_responses=None)
        empty = post_photo(sx.client, path)
        assert empty.status_code == 200 and empty.json()["candidates"] == []
        not_image = post_photo(sx.client, path, mime="text/plain")
        assert not_image.status_code == 415
        big = post_photo(sx.client, path, content=b"x" * (sx.settings.scan_max_image_bytes + 1))
        assert big.status_code == 413
        assert big.json()["error"]["code"] == "image_too_large"


class TestGatedSkip:
    def test_an_issued_scan_is_skipped_once_and_idempotently(self, settings):
        sx = make_sectioned(settings)
        scan_id = post_photo(sx.client, "/api/scan/v1/scan").json()["scan_id"]
        for _ in range(2):
            resp = sx.client.post("/api/scan/v1/skip", json={"scan_id": scan_id, "release_id": None})
            assert resp.status_code == 200 and resp.json() == {"status": "skipped"}
        lines = sx.journal_lines()
        assert [(l["scan_id"], l["outcome"]) for l in lines] == [(scan_id, "skipped")]

    def test_a_scan_never_issued_is_refused_and_nothing_is_journaled(self, settings):
        sx = make_sectioned(settings)
        issued = post_photo(sx.client, "/api/scan/v1/scan").json()["scan_id"]
        before = sx.session.journal.path.read_bytes() if sx.session.journal.path.exists() else b""
        session_id = sx.session.session_id
        for bogus in (
            "made-up", f"{session_id}-0", f"{session_id}-2", f"{session_id}-999",
            f"{session_id}-01", f"{session_id}--1", f"{session_id}-1x",
            f"other-{issued}", "",
        ):
            resp = sx.client.post(
                "/api/scan/v1/skip", json={"scan_id": bogus, "release_id": None}
            )
            assert resp.status_code == 409, bogus
            assert resp.json()["error"]["code"] == "unknown_scan"
        after = sx.session.journal.path.read_bytes() if sx.session.journal.path.exists() else b""
        assert after == before
        assert sx.client.get("/api/scan/v1/session").json()["entries"] == []

    def test_the_existing_skip_route_is_left_as_it_was(self, settings):
        sx = make_sectioned(settings)
        resp = sx.client.post("/api/skip", json={"scan_id": "made-up", "release_id": None})
        assert resp.status_code == 200
        assert [l["scan_id"] for l in sx.journal_lines()] == ["made-up"]
