"""The single composition point of the sectioned API (research R1).

Called by a user context right after the unchanged `create_web_app`, on
the same app object: the versioned routes act on that user's own state.
This is the only module that may import more than one section package
(guard-tested).
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import FastAPI

from collection_agent.api.chat.extras import ThreadExtras
from collection_agent.api.chat.routes import mount_chat
from collection_agent.api.collection.routes import mount_collection
from collection_agent.api.platform.capabilities import (
    CapabilityProvider,
    all_sections,
    install_gate,
)
from collection_agent.api.platform.routes import mount_platform
from collection_agent.api.platform.status import collection_state
from collection_agent.api.scan.routes import mount_scan
from collection_agent.api.static import mount_web_app
from collection_agent.scan.session import ScanSession
from collection_agent.snapshot.store import SnapshotStore
from collection_agent.web.chat import WebChat
from collection_agent.web.syncrun import SyncRunner


def mount_sectioned_api(
    app: FastAPI,
    *,
    store: SnapshotStore,
    scan_session: ScanSession,
    web_chat: WebChat,
    sync_runner: SyncRunner,
    username: str,
    scan_folder_id: int,
    client_factory: Callable[[], Any],
    web_app_dir: Path | None = None,
    user_id: str = "local",
    capabilities: CapabilityProvider | None = None,
) -> FastAPI:
    """`scan_folder_id` and `username` are passed in by the caller (the
    user context, which owns per-user values) — nothing under `api/` reads
    a per-user settings field. `capabilities` defaults to every section
    (local mode); a later feature supplies a per-user provider."""
    provider = capabilities or all_sections
    install_gate(app)

    extras = ThreadExtras(store)
    web_chat.turn_observer = extras.observe_turn

    mount_platform(
        app,
        user_id=user_id,
        username=username,
        capabilities=provider,
        store=store,
        scan_session=scan_session,
        sync_runner=sync_runner,
    )
    mount_scan(app, scan_session=scan_session, capabilities=provider)
    mount_chat(
        app,
        web_chat=web_chat,
        extras=extras,
        store=store,
        scan_session=scan_session,
        username=username,
        scan_folder_id=scan_folder_id,
        client_factory=client_factory,
        capabilities=provider,
        # 031: the header's status, said to the model on every turn
        collection_facts=lambda: collection_state(
            store, scan_session, sync_runner.status().state
        ),
    )
    mount_collection(
        app,
        username=username,
        scan_folder_id=scan_folder_id,
        client_factory=client_factory,
        capabilities=provider,
    )
    if web_app_dir is not None:
        mount_web_app(app, web_app_dir)
    return app
