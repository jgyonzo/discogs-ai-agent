"""The published description of the sectioned API (research R5).

`sectioned_openapi(app)` filters an app's OpenAPI document to the
versioned paths and the schemas they reference.
`collection-agent/contracts/collection-api-v1.openapi.json` is that
document for the reference app, committed and pinned by a test; the
`collection-web` component generates its types from the file.

    python -m collection_agent.api.openapi > contracts/collection-api-v1.openapi.json
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

from fastapi import FastAPI

VERSIONED = re.compile(r"^/api/[a-z]+/v\d+/")
PUBLISHED_PATH = (
    Path(__file__).resolve().parents[3]
    / "contracts"
    / "collection-api-v1.openapi.json"
)


def _refs(node: Any, found: set[str]) -> None:
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str) and ref.startswith("#/components/schemas/"):
            found.add(ref.rsplit("/", 1)[1])
        for value in node.values():
            _refs(value, found)
    elif isinstance(node, list):
        for value in node:
            _refs(value, found)


def sectioned_openapi(app: FastAPI) -> dict[str, Any]:
    full = app.openapi()
    paths = {p: v for p, v in sorted(full.get("paths", {}).items()) if VERSIONED.match(p)}
    schemas = full.get("components", {}).get("schemas", {})
    wanted: set[str] = set()
    _refs(paths, wanted)
    frontier = set(wanted)
    while frontier:  # transitive closure over referenced schemas
        nxt: set[str] = set()
        for name in frontier:
            _refs(schemas.get(name, {}), nxt)
        frontier = nxt - wanted
        wanted |= nxt
    return {
        "openapi": full.get("openapi", "3.1.0"),
        "info": {"title": "Collection API", "version": "1"},
        "paths": paths,
        "components": {"schemas": {n: schemas[n] for n in sorted(wanted) if n in schemas}},
    }


def reference_app() -> FastAPI:
    """A local-user app built from inert placeholders — no token, no
    network, no LLM — whose only purpose is to carry the route table."""
    from collection_agent.api.compose import mount_sectioned_api
    from collection_agent.scan.journal import ScanJournal
    from collection_agent.scan.session import ScanSession
    from collection_agent.settings import Settings
    from collection_agent.snapshot.store import SnapshotStore
    from collection_agent.web.agent_factory import build_web_agent
    from collection_agent.web.chat import WebChat
    from collection_agent.web.server import create_web_app
    from collection_agent.web.syncrun import SyncRunner

    tmp = Path(tempfile.mkdtemp(prefix="collection-api-openapi-"))
    snapshot_file = tmp / "snapshot.json"
    journal_dir = tmp / "scan-sessions"
    settings = Settings(
        _env_file=None,
        SNAPSHOT_PATH=snapshot_file,
        COLLECTION_AGENT_SCAN_JOURNAL_DIR=journal_dir,
    )
    # paths are used directly: this module reads no per-user settings field
    store = SnapshotStore(snapshot_file)
    session = ScanSession(ScanJournal(journal_dir, "reference"))
    runner = SyncRunner(settings, store, client_factory=lambda: None)
    agent = build_web_agent(
        settings, store, None, sync_starter=runner.start,
        organize_client_factory=lambda: None,
    )
    chat = WebChat(agent, settings, store, client_factory=lambda: None)
    app = create_web_app(
        settings=settings, llm_client=None, discogs_client=None, store=store,
        scan_session=session, username="reference", web_chat=chat,
        sync_runner=runner,
    )
    return mount_sectioned_api(
        app, store=store, scan_session=session, web_chat=chat,
        sync_runner=runner, username="reference", scan_folder_id=1,
        client_factory=lambda: None,
    )


def render() -> str:
    return json.dumps(sectioned_openapi(reference_app()), indent=2, sort_keys=True) + "\n"


if __name__ == "__main__":
    sys.stdout.write(render())
