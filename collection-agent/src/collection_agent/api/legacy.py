"""Find the endpoint function an app already serves at a path.

The sectioned routes re-register these SAME function objects under their
versioned paths (research R1): the handlers are closures over the per-app
state built by `scan.server.create_app` / `web.server.create_web_app`, so
sharing the function is what makes a versioned route and its unversioned
twin one behavior over one state — with no edit to those modules.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import FastAPI
from fastapi.routing import APIRoute


class LegacyRouteMissing(LookupError):
    """The app does not serve the expected unversioned route."""


def legacy_endpoint(app: FastAPI, method: str, path: str) -> Callable[..., Any]:
    wanted = method.upper()
    for route in app.routes:
        if (
            isinstance(route, APIRoute)
            and route.path == path
            and wanted in route.methods
        ):
            return route.endpoint
    raise LegacyRouteMissing(f"no {wanted} {path} route on this app")
