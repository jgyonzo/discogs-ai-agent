"""029 T018/T019 — the implicit local user's app is the pre-029 app
(spec SC-003, FR-005/FR-006; contracts/user-context.md §7 invariant 10).

The same scripted cycle — scan, duplicate double-confirm, add, manual
search, master versions, skip, chat, propose, confirm, sync — runs against
(a) `create_web_app` composed directly, exactly as 028's tests compose it,
and (b) `ContextRegistry.local().web_app()`, with identically scripted
collaborators and the same fixed clock. Every response must match byte
for byte, and so must the journals.

Two values are random or wall-clock by design and are masked before
comparing: the move plan's `plan_id` and the sync's `finished_at`.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

from collection_agent.models import Completeness
from collection_agent.snapshot.store import SnapshotStore
from collection_agent.tenancy.registry import ContextRegistry

from tests.conftest import make_record, make_snapshot
from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.fake_client import FakeDiscogsClient
from tests.fixtures.tenancy import DualStubLLM
from tests.integration.test_web_app_composition import _fixed_clock, make_web_client

EVIDENCE = json.dumps(
    {"artist": "Alex Smoke", "title": "Simple Things", "barcode": "720642442524"}
)
VISION_SCRIPT = [EVIDENCE, EVIDENCE]
CHAT_SCRIPT = [
    ("text", "You own two records."),
    ("tool", "filter_records", {"criteria": [{"attribute": "artist", "value": "Test Artist"}]}),
    ("tool", "propose_moves", {"use_last_listing": True, "target_folder_name": "Techno"}),
    ("text", "I prepared a plan — confirm in the app."),
]
SEARCH = {
    "barcode": payloads.search_page(
        [payloads.search_result(101, master_id=5001), payloads.search_result(102)]
    ),
    "q": payloads.search_page([payloads.search_result(303)]),
}
VERSIONS = payloads.versions_page(
    [payloads.version_item(101), payloads.version_item(111), payloads.version_item(112)]
)


def _snapshot():
    return make_snapshot(
        [
            make_record(11, release_id=101, title="Alpha EP"),
            make_record(12, release_id=102, title="Beta LP"),
        ]
    )


def _run_sync_stub(*_args, **_kwargs):
    return SimpleNamespace(completeness=Completeness.COMPLETE)


def _script(discogs: FakeDiscogsClient) -> FakeDiscogsClient:
    discogs.search_responses.update(SEARCH)
    discogs.versions_responses[5001] = VERSIONS
    discogs.live_instances = {11: (101, 1), 12: (102, 1)}
    return discogs


def _direct(settings):
    """The pre-029 composition, via 028's own helper."""
    store = SnapshotStore(settings.snapshot_path)
    client, discogs, _session, runner, *_ = make_web_client(
        settings,
        store,
        vision_script=list(VISION_SCRIPT),
        chat_script=list(CHAT_SCRIPT),
        snapshot=_snapshot(),
        run_sync_fn=_run_sync_stub,
    )
    _script(discogs)
    return client, discogs, runner


def _through_local_context(settings):
    store = SnapshotStore(settings.snapshot_path)
    store.save(_snapshot())
    discogs = _script(FakeDiscogsClient())
    registry = ContextRegistry(
        settings,
        lambda: DualStubLLM(
            vision_script=list(VISION_SCRIPT), chat_script=list(CHAT_SCRIPT)
        ),
        client_factory=lambda _s, *, auth, budget, notify: discogs,
        run_sync_fn=_run_sync_stub,
        clock=_fixed_clock,
    )
    ctx = registry.local()
    return TestClient(ctx.web_app()), discogs, ctx


def _mask(body):
    if isinstance(body, dict):
        return {
            k: ("<masked>" if k in ("plan_id", "finished_at") and v else _mask(v))
            for k, v in body.items()
        }
    if isinstance(body, list):
        return [_mask(v) for v in body]
    return body


def drive_full_cycle(client, runner):
    out = []

    def record(resp):
        out.append((resp.status_code, json.dumps(_mask(resp.json()), sort_keys=True)))
        return resp

    record(client.get("/api/health"))
    scan = record(
        client.post("/api/scan", files={"photo": ("r.jpg", b"fake-jpeg", "image/jpeg")})
    )
    scan_id = scan.json()["scan_id"]
    record(
        client.get(
            "/api/master-versions", params={"scan_id": scan_id, "master_id": 5001}
        )
    )
    record(
        client.get(
            "/api/master-versions", params={"scan_id": scan_id, "master_id": 9999}
        )
    )
    record(
        client.post(
            "/api/add",
            json={"scan_id": scan_id, "release_id": 101, "confirm_duplicate": False},
        )
    )
    record(
        client.post(
            "/api/add",
            json={"scan_id": scan_id, "release_id": 101, "confirm_duplicate": True},
        )
    )
    record(
        client.post(
            "/api/add",
            json={"scan_id": scan_id, "release_id": 424242, "confirm_duplicate": False},
        )
    )
    scan2 = record(
        client.post("/api/scan", files={"photo": ("r2.jpg", b"fake-jpeg-2", "image/jpeg")})
    )
    record(
        client.get(
            "/api/master-versions", params={"scan_id": scan_id, "master_id": 5001}
        )
    )  # first cycle was superseded
    search = record(client.get("/api/search", params={"q": "something else"}))
    record(
        client.post(
            "/api/skip", json={"scan_id": search.json()["scan_id"], "release_id": None}
        )
    )
    record(client.get("/api/session"))
    assert scan2.status_code == 200

    record(client.post("/api/chat", json={"text": ""}))
    record(client.post("/api/chat", json={"text": "how many records do I own?"}))
    propose = record(
        client.post("/api/chat", json={"text": "move my Test Artist records to Techno"})
    )
    plan_id = propose.json()["pending_plan"]["plan_id"]
    record(client.post("/api/chat/plan/confirm", json={"plan_id": "not-the-plan"}))
    record(client.post("/api/chat/plan/confirm", json={"plan_id": plan_id}))
    record(client.post("/api/chat/plan/confirm", json={"plan_id": plan_id}))
    record(client.get("/api/chat/history"))

    record(client.get("/api/collection/status"))
    record(client.post("/api/sync"))
    runner.join(timeout=10)
    record(client.get("/api/collection/status"))
    return out


def _two_settings(settings, tmp_path):
    """Separate data locations so the two runs never share a file."""
    return [
        settings.model_copy(
            update={
                "snapshot_path": tmp_path / name / "snapshot.json",
                "scan_journal_dir": tmp_path / name / "scan-sessions",
                "users_dir": tmp_path / name / "users",
            }
        )
        for name in ("direct", "local")
    ]


def test_full_cycle_byte_equal_between_direct_and_local_context(settings, tmp_path):
    direct_settings, local_settings = _two_settings(settings, tmp_path)

    direct_client, direct_discogs, direct_runner = _direct(direct_settings)
    local_client, local_discogs, ctx = _through_local_context(local_settings)

    direct = drive_full_cycle(direct_client, direct_runner)
    local = drive_full_cycle(local_client, ctx.sync_runner)

    assert len(direct) == 22
    for step, (expected, actual) in enumerate(zip(direct, local)):
        assert actual == expected, f"step {step} differs"

    # the same writes reached "Discogs", in the same order. One add: 101 is
    # already in the snapshot, so the first tap asks for the duplicate
    # confirmation and only the confirmed second tap writes.
    assert local_discogs.adds == direct_discogs.adds == [("test_user", 1, 101)]
    assert local_discogs.moves == direct_discogs.moves
    assert len(local_discogs.moves) == 2
    assert local_discogs.searches == direct_discogs.searches
    assert local_discogs.versions_calls == direct_discogs.versions_calls

    # journals: same file name, line for line
    direct_journal = direct_settings.scan_journal_dir / "20260712-183000Z.jsonl"
    local_journal = ctx.scan_session.journal.path
    assert local_journal.name == direct_journal.name
    assert local_journal.read_text(encoding="utf-8") == direct_journal.read_text(
        encoding="utf-8"
    )
    # snapshots: byte for byte (patched in place by the confirmed moves)
    assert local_settings.snapshot_path.read_bytes() == (
        direct_settings.snapshot_path.read_bytes()
    )


def test_local_context_keeps_its_data_at_the_deployment_paths(settings, tmp_path):
    """T019 / FR-006: nothing moves, nothing new appears."""
    _direct_settings, local_settings = _two_settings(settings, tmp_path)
    client, _discogs, ctx = _through_local_context(local_settings)
    drive_full_cycle(client, ctx.sync_runner)

    root = tmp_path / "local"
    produced = sorted(
        str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()
    )
    assert produced == [
        "scan-sessions/20260712-183000Z.jsonl",
        "snapshot.json",
        "snapshot.json.live-writes",
    ]
    assert not local_settings.users_dir.exists()
    assert ctx.store.path == local_settings.snapshot_path


def test_local_context_and_plain_store_read_each_others_files(settings, tmp_path):
    """T019: a snapshot written through the context is the same file the
    pre-029 construction reads — and the reverse. No migration step."""
    _direct_settings, local_settings = _two_settings(settings, tmp_path)
    client, _discogs, ctx = _through_local_context(local_settings)
    drive_full_cycle(client, ctx.sync_runner)

    plain = SnapshotStore(local_settings.snapshot_path)  # the pre-029 way
    assert plain.load().model_dump() == ctx.store.load().model_dump()
    assert {r.folder_id for r in plain.load().records} == {3}  # the moves landed

    plain.save(_snapshot())  # written the pre-029 way…
    assert {r.folder_id for r in ctx.store.load().records} == {1}  # …read by the context
    status = client.get("/api/collection/status").json()
    assert status["snapshot"] is not None
