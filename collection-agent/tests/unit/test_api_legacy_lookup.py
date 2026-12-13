"""030 T007: the lookup returns the SAME function object the app serves."""

import pytest
from fastapi import FastAPI

from collection_agent.api.legacy import LegacyRouteMissing, legacy_endpoint


def _app():
    app = FastAPI()

    @app.get("/api/thing")
    def read_thing():
        return {"n": 1}

    @app.post("/api/thing")
    def write_thing():
        return {"n": 2}

    return app, read_thing, write_thing


def test_returns_the_registered_function_by_method_and_path():
    app, read_thing, write_thing = _app()
    assert legacy_endpoint(app, "GET", "/api/thing") is read_thing
    assert legacy_endpoint(app, "post", "/api/thing") is write_thing


def test_missing_route_is_a_clear_error():
    app, *_ = _app()
    with pytest.raises(LegacyRouteMissing, match="DELETE /api/thing"):
        legacy_endpoint(app, "DELETE", "/api/thing")
    with pytest.raises(LegacyRouteMissing):
        legacy_endpoint(app, "GET", "/api/other")
