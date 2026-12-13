"""Collection section v1: status and sync are the 028 endpoint functions;
`folders` is a live read of the user's folders (contracts §1)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import Depends, FastAPI

from collection_agent.api.collection.models import (
    FoldersResponse,
    FolderView,
    SyncStarted,
)
from collection_agent.api.errors import error_response, error_responses
from collection_agent.api.legacy import legacy_endpoint
from collection_agent.api.platform.capabilities import (
    CapabilityProvider,
    require_section,
)
from collection_agent.web.models import CollectionStatusResponse

PREFIX = "/api/collection/v1"


def mount_collection(
    app: FastAPI,
    *,
    username: str,
    scan_folder_id: int,
    client_factory: Callable[[], Any],
    capabilities: CapabilityProvider,
) -> None:
    gate = [Depends(require_section("collection", capabilities))]

    def folders():
        client = client_factory()
        try:
            live = client.get_folders(username)
        except Exception as exc:
            return error_response(
                502, "discogs_error", f"Could not read the folders: {exc}"
            )
        finally:
            close = getattr(client, "close", None)
            if close:
                close()
        return FoldersResponse(
            folders=[
                FolderView(
                    folder_id=int(f["id"]),
                    name=str(f["name"]),
                    count=int(f.get("count", 0) or 0),
                    is_scan_target=int(f["id"]) == scan_folder_id,
                )
                for f in live
                if int(f["id"]) != 0  # "All" is virtual, never a destination
            ]
        )

    app.add_api_route(
        f"{PREFIX}/status",
        legacy_endpoint(app, "GET", "/api/collection/status"),
        methods=["GET"], response_model=CollectionStatusResponse,
        responses=error_responses(403), dependencies=gate, tags=["collection"],
    )
    app.add_api_route(
        f"{PREFIX}/sync",
        legacy_endpoint(app, "POST", "/api/sync"),
        methods=["POST"], status_code=202, response_model=SyncStarted,
        responses=error_responses(403, 409), dependencies=gate,
        tags=["collection"],
    )
    app.add_api_route(
        f"{PREFIX}/folders", folders, methods=["GET"],
        response_model=FoldersResponse, responses=error_responses(403, 502),
        dependencies=gate, tags=["collection"],
    )
