"""030 T077 (US10-1): a second version of one section can be added without
changing any existing version of any section."""

from fastapi import APIRouter

from tests.fixtures.sectioned import CHAT_SCRIPT, V1, drive_cycle, make_sectioned, twin_settings


def test_adding_scan_v2_changes_no_v1_answer(settings, tmp_path):
    a, b = twin_settings(settings, tmp_path)
    plain = make_sectioned(a, chat_script=CHAT_SCRIPT)
    extended = make_sectioned(b, chat_script=CHAT_SCRIPT)

    v2 = APIRouter(prefix="/api/scan/v2")

    @v2.get("/session")
    def session_v2():
        return {"session": {"id": extended.session.session_id}, "items": []}

    @v2.post("/skip")
    def skip_v2():
        return {"ok": True}

    extended.app.include_router(v2)

    assert drive_cycle(extended, V1) == drive_cycle(plain, V1)
    assert extended.client.get("/api/scan/v2/session").json()["items"] == []
    assert set(extended.client.get("/api/scan/v1/session").json()) == {"session_id", "entries"}
    assert extended.client.get("/api/platform/v1/me").json()["api"]["scan"] == 1
