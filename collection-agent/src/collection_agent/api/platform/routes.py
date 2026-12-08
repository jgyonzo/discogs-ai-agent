"""Platform routes — never gated (contracts/platform-api.md)."""

from __future__ import annotations

from fastapi import FastAPI

from collection_agent.api.platform.capabilities import (
    ALL_SECTIONS,
    CapabilityProvider,
)
from collection_agent.api.platform.models import (
    MeResponse,
    PlatformStatusResponse,
    UserView,
)
from collection_agent.api.platform.status import collection_state
from collection_agent.scan.session import ScanSession
from collection_agent.snapshot.store import SnapshotStore
from collection_agent.web.syncrun import SyncRunner

PREFIX = "/api/platform/v1"
API_VERSIONS = {"scan": 1, "chat": 1, "collection": 1, "platform": 1}


def mount_platform(
    app: FastAPI,
    *,
    user_id: str,
    username: str,
    capabilities: CapabilityProvider,
    store: SnapshotStore,
    scan_session: ScanSession,
    sync_runner: SyncRunner,
) -> None:
    def me() -> MeResponse:
        enabled = capabilities()
        return MeResponse(
            user=UserView(
                id=user_id, display_name=username, discogs_username=username
            ),
            # stable order, whatever the provider's set order
            sections=[s for s in ALL_SECTIONS if s in enabled],
            api=dict(API_VERSIONS),
        )

    def status() -> PlatformStatusResponse:
        sync = sync_runner.status()
        return PlatformStatusResponse(
            collection=collection_state(store, scan_session, sync.state),
            sync=sync,
        )

    app.add_api_route(
        f"{PREFIX}/me", me, methods=["GET"], response_model=MeResponse,
        tags=["platform"],
    )
    app.add_api_route(
        f"{PREFIX}/status", status, methods=["GET"],
        response_model=PlatformStatusResponse, tags=["platform"],
    )
