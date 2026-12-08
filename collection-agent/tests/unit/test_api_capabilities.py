"""030 T013: one provider drives both the report and the gate (SC-009)."""

import pytest

from tests.fixtures.sectioned import make_sectioned, post_photo

SCAN = [
    ("GET", "/api/scan/v1/search?q=x"),
    ("GET", "/api/scan/v1/master-versions?scan_id=s&master_id=1"),
    ("POST", "/api/scan/v1/add"),
    ("POST", "/api/scan/v1/skip"),
    ("GET", "/api/scan/v1/session"),
]
CHAT = [
    ("POST", "/api/chat/v1/messages"),
    ("GET", "/api/chat/v1/history"),
    ("POST", "/api/chat/v1/plan/confirm"),
    ("POST", "/api/chat/v1/plan/cancel"),
    ("POST", "/api/chat/v1/plan/from-scans"),
]
COLLECTION = [
    ("GET", "/api/collection/v1/status"),
    ("POST", "/api/collection/v1/sync"),
    ("GET", "/api/collection/v1/folders"),
]
ROUTES = {"scan": SCAN, "chat": CHAT, "collection": COLLECTION}


def test_local_default_enables_everything(settings):
    sx = make_sectioned(settings)
    me = sx.client.get("/api/platform/v1/me").json()
    assert me == {
        "user": {"id": "local", "display_name": "test_user", "discogs_username": "test_user"},
        "sections": ["scan", "chat", "collection"],
        "mode": "local",
        "api": {"scan": 1, "chat": 1, "collection": 1, "platform": 1},
    }


@pytest.mark.parametrize("disabled", ["scan", "chat", "collection"])
def test_a_disabled_section_is_refused_on_every_route_and_absent_from_me(
    settings, disabled
):
    enabled = frozenset({"scan", "chat", "collection"} - {disabled})
    sx = make_sectioned(settings, capabilities=lambda: enabled)
    client = sx.client

    assert disabled not in client.get("/api/platform/v1/me").json()["sections"]
    for method, path in ROUTES[disabled]:
        resp = client.request(method, path, json={})
        assert resp.status_code == 403, (method, path)
        assert resp.json()["error"]["code"] == "section_disabled"
    if disabled == "scan":
        resp = post_photo(client, "/api/scan/v1/scan")
        assert resp.status_code == 403
    # the gate runs before anything else: nothing happened
    assert sx.journal_lines() == []
    assert sx.discogs.adds == [] and sx.discogs.moves == []
    assert sx.chat_llm.requests == []

    # the other sections and the platform still answer
    for section, routes in ROUTES.items():
        if section == disabled:
            continue
        method, path = routes[-1] if section != "chat" else routes[1]
        assert client.request(method, path).status_code != 403
    assert client.get("/api/platform/v1/status").status_code == 200


def test_the_gate_follows_the_provider_at_request_time(settings):
    enabled = {"scan", "chat", "collection"}
    sx = make_sectioned(settings, capabilities=lambda: frozenset(enabled))
    assert sx.client.get("/api/chat/v1/history").status_code == 200
    enabled.discard("chat")
    assert sx.client.get("/api/chat/v1/history").status_code == 403


def test_legacy_routes_are_not_gated(settings):
    sx = make_sectioned(settings, capabilities=lambda: frozenset())
    assert sx.client.get("/api/session").status_code == 200
    assert sx.client.get("/api/chat/history").status_code == 200
    assert sx.client.get("/api/collection/status").status_code == 200
