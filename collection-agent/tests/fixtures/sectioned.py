"""030 harness: apps carrying the sectioned API next to the legacy routes.

`make_sectioned` composes exactly as a user context does (028's
`make_web_client`, then `mount_sectioned_api` on the same app) while
keeping handles on every collaborator and allowing a capability provider
or a web-app directory to be injected. `drive_cycle` runs one scripted
full cycle through either route family.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from fastapi.testclient import TestClient

from collection_agent.api.compose import mount_sectioned_api
from collection_agent.models import Completeness
from collection_agent.snapshot.store import SnapshotStore

from tests.conftest import make_record, make_snapshot
from tests.fixtures import discogs_payloads as payloads
from tests.integration.test_web_app_composition import make_web_client

EVIDENCE = json.dumps(
    {"artist": "Alex Smoke", "title": "Simple Things", "barcode": "720642442524"}
)
SEARCH = {
    "barcode": payloads.search_page(
        [payloads.search_result(101, master_id=5001), payloads.search_result(102)]
    ),
    "q": payloads.search_page([payloads.search_result(303)]),
}
VERSIONS = payloads.versions_page(
    [payloads.version_item(101), payloads.version_item(111), payloads.version_item(112)]
)
CHAT_SCRIPT = [
    ("text", "You own two records."),
    ("tool", "filter_records", {"criteria": [{"attribute": "artist", "value": "Test Artist"}]}),
    ("tool", "propose_moves", {"use_last_listing": True, "target_folder_name": "Techno"}),
    ("text", "I prepared a plan."),
]

LEGACY = {
    "scan": "/api/scan",
    "search": "/api/search",
    "master_versions": "/api/master-versions",
    "add": "/api/add",
    "skip": "/api/skip",
    "session": "/api/session",
    "chat": "/api/chat",
    "history": "/api/chat/history",
    "confirm": "/api/chat/plan/confirm",
    "cancel": "/api/chat/plan/cancel",
    "status": "/api/collection/status",
    "sync": "/api/sync",
}
V1 = {
    "scan": "/api/scan/v1/scan",
    "search": "/api/scan/v1/search",
    "master_versions": "/api/scan/v1/master-versions",
    "add": "/api/scan/v1/add",
    "skip": "/api/scan/v1/skip",
    "session": "/api/scan/v1/session",
    "chat": "/api/chat/v1/messages",
    "history": "/api/chat/v1/history",
    "confirm": "/api/chat/v1/plan/confirm",
    "cancel": "/api/chat/v1/plan/cancel",
    "status": "/api/collection/v1/status",
    "sync": "/api/collection/v1/sync",
}


def default_snapshot():
    return make_snapshot(
        [
            make_record(11, release_id=101, title="Alpha EP"),
            make_record(12, release_id=102, title="Beta LP"),
        ]
    )


def run_sync_stub(*_args, **_kwargs):
    return SimpleNamespace(completeness=Completeness.COMPLETE)


@dataclass
class Sectioned:
    client: TestClient
    discogs: Any
    session: Any
    runner: Any
    web_chat: Any
    chat_llm: Any
    store: SnapshotStore
    settings: Any

    @property
    def app(self):
        return self.client.app

    def journal_lines(self) -> list[dict]:
        path = self.session.journal.path
        if not path.exists():
            return []
        return [json.loads(line) for line in path.read_text().splitlines()]


def make_sectioned(
    settings,
    store=None,
    *,
    vision_script=None,
    chat_script=None,
    snapshot="default",
    search_responses=SEARCH,
    capabilities=None,
    web_app_dir=None,
    scan_folder_id=1,
    run_sync_fn=run_sync_stub,
    mount=True,
) -> Sectioned:
    store = store or SnapshotStore(settings.snapshot_path)
    snap = default_snapshot() if snapshot == "default" else snapshot
    client, discogs, session, runner, web_chat, chat_llm = make_web_client(
        settings,
        store,
        vision_script=list(vision_script) if vision_script is not None else [EVIDENCE] * 4,
        search_responses=search_responses,
        chat_script=list(chat_script) if chat_script is not None else [],
        snapshot=snap,
        run_sync_fn=run_sync_fn,
    )
    discogs.versions_responses[5001] = VERSIONS
    discogs.live_instances = {11: (101, 1), 12: (102, 1)}
    if mount:
        mount_sectioned_api(
            client.app,
            store=store,
            scan_session=session,
            web_chat=web_chat,
            sync_runner=runner,
            username="test_user",
            scan_folder_id=scan_folder_id,
            client_factory=lambda: discogs,
            web_app_dir=web_app_dir,
            capabilities=capabilities,
        )
    return Sectioned(client, discogs, session, runner, web_chat, chat_llm, store, settings)


def twin_settings(settings, tmp_path, names=("a", "b")):
    """Separate data locations so twin apps never share a file."""
    return [
        settings.model_copy(
            update={
                "snapshot_path": tmp_path / name / "snapshot.json",
                "scan_journal_dir": tmp_path / name / "scan-sessions",
            }
        )
        for name in names
    ]


def post_photo(client, path, content=b"fake-jpeg-bytes", mime="image/jpeg"):
    return client.post(path, files={"photo": ("record.jpg", content, mime)})


def mask(body):
    if isinstance(body, dict):
        return {
            # "at" is a chat entry's wall-clock second: two cycles compared
            # across a second boundary differed on it alone (seen 2026-12-30)
            k: ("<masked>" if k in ("plan_id", "finished_at", "at") and v else mask(v))
            for k, v in body.items()
        }
    if isinstance(body, list):
        return [mask(v) for v in body]
    return body


def drive_cycle(sx: Sectioned, routes: dict[str, str]) -> list[tuple[str, int, Any]]:
    """Scan → versions → duplicate refusal → add → search → skip → chat →
    plan → confirm → sync, through one route family. Returns
    (step, status, masked body) per call."""
    client = sx.client
    out: list[tuple[str, int, Any]] = []

    def rec(step, resp):
        out.append((step, resp.status_code, mask(resp.json())))
        return resp

    scan = rec("scan", post_photo(client, routes["scan"]))
    scan_id = scan.json()["scan_id"]
    rec(
        "versions",
        client.get(routes["master_versions"], params={"scan_id": scan_id, "master_id": 5001}),
    )
    rec(
        "versions_unknown",
        client.get(routes["master_versions"], params={"scan_id": scan_id, "master_id": 9999}),
    )
    rec(
        "add_dup_refused",
        client.post(routes["add"], json={"scan_id": scan_id, "release_id": 101, "confirm_duplicate": False}),
    )
    rec(
        "add",
        client.post(routes["add"], json={"scan_id": scan_id, "release_id": 101, "confirm_duplicate": True}),
    )
    rec(
        "add_not_offered",
        client.post(routes["add"], json={"scan_id": scan_id, "release_id": 424242, "confirm_duplicate": False}),
    )
    search = rec("search", client.get(routes["search"], params={"q": "something else"}))
    rec("skip", client.post(routes["skip"], json={"scan_id": search.json()["scan_id"], "release_id": None}))
    rec("session", client.get(routes["session"]))

    rec("chat_empty", client.post(routes["chat"], json={"text": ""}))
    rec("chat", client.post(routes["chat"], json={"text": "how many records do I own?"}))
    propose = rec("chat_plan", client.post(routes["chat"], json={"text": "move my Test Artist records to Techno"}))
    plan_id = propose.json()["pending_plan"]["plan_id"]
    rec("confirm_wrong", client.post(routes["confirm"], json={"plan_id": "not-the-plan"}))
    rec("confirm", client.post(routes["confirm"], json={"plan_id": plan_id}))
    rec("confirm_again", client.post(routes["confirm"], json={"plan_id": plan_id}))
    rec("history", client.get(routes["history"]))

    rec("status", client.get(routes["status"]))
    rec("sync", client.post(routes["sync"]))
    sx.runner.join(timeout=10)
    rec("status_after", client.get(routes["status"]))
    return out
