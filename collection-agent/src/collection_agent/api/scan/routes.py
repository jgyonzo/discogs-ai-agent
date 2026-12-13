"""Scan section v1: the 022/026 endpoint functions, re-registered under
`/api/scan/v1/` (research R1/R2), plus the one behavioral difference — a
skip for a scan this session never issued is refused (research R4).
"""

from __future__ import annotations

from fastapi import Depends, FastAPI

from collection_agent.api.errors import error_response, error_responses
from collection_agent.api.legacy import legacy_endpoint
from collection_agent.api.platform.capabilities import (
    CapabilityProvider,
    require_section,
)
from collection_agent.scan.models import (
    AddResponse,
    ScanResponse,
    SessionResponse,
    SkipRequest,
    VersionsResponse,
)
from collection_agent.scan.session import ScanSession

PREFIX = "/api/scan/v1"


def was_issued(session: ScanSession, scan_id: str) -> bool:
    """True iff `session.next_scan_id()` produced this id (its only issuer:
    `"{session_id}-{seq}"`, seq counting from 1)."""
    prefix = f"{session.session_id}-"
    if not scan_id.startswith(prefix):
        return False
    tail = scan_id[len(prefix):]
    if not tail.isascii() or not tail.isdigit() or tail != str(int(tail)):
        return False
    return 1 <= int(tail) <= session.seq


def mount_scan(
    app: FastAPI, *, scan_session: ScanSession, capabilities: CapabilityProvider
) -> None:
    gate = [Depends(require_section("scan", capabilities))]
    legacy_skip = legacy_endpoint(app, "POST", "/api/skip")

    def skip(req: SkipRequest):
        if not was_issued(scan_session, req.scan_id):
            return error_response(
                409,
                "unknown_scan",
                "That scan does not belong to this session — nothing was recorded.",
            )
        return legacy_skip(req)

    def route(method, leaf, legacy_path, model, *errors):
        app.add_api_route(
            f"{PREFIX}/{leaf}",
            legacy_endpoint(app, method, legacy_path),
            methods=[method],
            response_model=model,
            responses=error_responses(403, *errors),
            dependencies=gate,
            tags=["scan"],
        )

    route("POST", "scan", "/api/scan", ScanResponse, 409, 413, 415, 500, 502)
    route("GET", "search", "/api/search", ScanResponse, 400, 500, 502)
    route(
        "GET", "master-versions", "/api/master-versions", VersionsResponse,
        409, 502,
    )
    route("POST", "add", "/api/add", AddResponse, 409, 500, 502)
    route("GET", "session", "/api/session", SessionResponse)
    app.add_api_route(
        f"{PREFIX}/skip",
        skip,
        methods=["POST"],
        responses=error_responses(403, 409, 500),
        dependencies=gate,
        tags=["scan"],
    )
