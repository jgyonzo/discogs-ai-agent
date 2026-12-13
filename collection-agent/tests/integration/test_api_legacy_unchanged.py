"""030 T028 (US11): mounting the sectioned API changes nothing that exists."""

from fastapi.routing import APIRoute

from collection_agent.api.legacy import legacy_endpoint

from tests.fixtures.sectioned import LEGACY, V1, make_sectioned

LEGACY_ROUTES = [
    ("GET", "/"),
    ("GET", "/api/health"),
    ("POST", "/api/scan"),
    ("GET", "/api/search"),
    ("GET", "/api/master-versions"),
    ("POST", "/api/add"),
    ("POST", "/api/skip"),
    ("GET", "/api/session"),
    ("POST", "/api/chat"),
    ("GET", "/api/chat/history"),
    ("POST", "/api/chat/plan/confirm"),
    ("POST", "/api/chat/plan/cancel"),
    ("GET", "/api/collection/status"),
    ("POST", "/api/sync"),
]
SHARED = ["scan", "search", "master_versions", "add", "session", "cancel", "status", "sync"]
METHOD = {"scan": "POST", "search": "GET", "master_versions": "GET", "add": "POST",
          "session": "GET", "cancel": "POST", "status": "GET", "sync": "POST"}


def _table(app):
    return {
        (method, route.path): route.endpoint
        for route in app.routes
        if isinstance(route, APIRoute)
        for method in route.methods
    }


def test_every_legacy_route_keeps_its_endpoint_function(settings, tmp_path):
    from tests.fixtures.sectioned import twin_settings

    bare_settings, mounted_settings = twin_settings(settings, tmp_path)
    bare = make_sectioned(bare_settings, mount=False)
    before = _table(bare.app)
    assert set(LEGACY_ROUTES) <= set(before)

    mounted = make_sectioned(mounted_settings)
    after = _table(mounted.app)
    # same set of unversioned routes, nothing removed or replaced
    assert {k for k in after if "/v1/" not in k[1]} == set(before)
    # and on one app, mounting leaves each legacy function object in place
    probe = make_sectioned(settings, mount=False)
    pre = _table(probe.app)
    from collection_agent.api.compose import mount_sectioned_api

    mount_sectioned_api(
        probe.app, store=probe.store, scan_session=probe.session,
        web_chat=probe.web_chat, sync_runner=probe.runner, username="test_user",
        scan_folder_id=1, client_factory=lambda: probe.discogs,
    )
    post = _table(probe.app)
    for key in LEGACY_ROUTES:
        assert post[key] is pre[key], key


def test_shared_v1_routes_are_the_same_function_objects(settings):
    app = make_sectioned(settings).app
    for name in SHARED:
        assert legacy_endpoint(app, METHOD[name], V1[name]) is legacy_endpoint(
            app, METHOD[name], LEGACY[name]
        ), name


def test_the_existing_page_is_served_byte_for_byte(settings, tmp_path):
    from tests.fixtures.sectioned import twin_settings

    a, b = twin_settings(settings, tmp_path)
    bare = make_sectioned(a, mount=False).client.get("/")
    mounted = make_sectioned(b).client.get("/")
    assert mounted.status_code == 200 and mounted.content == bare.content
    assert "/v1/" not in mounted.text  # the existing page uses only its own routes


def test_legacy_history_and_reply_carry_no_new_field(settings):
    sx = make_sectioned(settings, chat_script=[("text", "hello")])
    reply = sx.client.post("/api/chat", json={"text": "hi"}).json()
    assert set(reply) == {"reply", "pending_plan"}
    history = sx.client.get("/api/chat/history").json()
    assert set(history) == {"entries", "pending_plan", "snapshot_state"}
    for entry in history["entries"]:
        assert "blocks" not in entry and "plan_result" not in entry
