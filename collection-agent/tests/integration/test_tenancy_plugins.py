"""029 T030 — the next features have a place to plug in (spec US5,
FR-017/FR-018, SC-008).

Per-user Discogs authorization (D5) replaces one user's credential
strategy; usage metering (D6) wraps one user's LLM handle. Both are
substitutions at the registry — this file drives the UNCHANGED app and the
REAL Discogs client and never touches the code that issues requests.
"""

from __future__ import annotations

import json
import re
from types import SimpleNamespace

import httpx

from collection_agent.discogs.client import DiscogsClient
from collection_agent.discogs.ratelimit import RateLimitGovernor
from collection_agent.snapshot.store import SnapshotStore
from collection_agent.tenancy.context import UserProfile
from collection_agent.tenancy.registry import ContextRegistry

from fastapi.testclient import TestClient

from tests.conftest import make_record, make_snapshot
from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.tenancy import (
    ALICE,
    BOB,
    DualStubLLM,
    MarkerAuth,
    StaticDirectory,
    alice_collection,
    bob_collection,
    fixed_clock,
)
from tests.integration.test_web_app_composition import make_web_client

EVIDENCE = json.dumps({"artist": "Some Artist", "title": "Some Title"})
MOVE_SCRIPT = [
    ("tool", "filter_records", {"criteria": [{"attribute": "artist", "value": "Jazz Cat"}]}),
    ("tool", "propose_moves", {"use_last_listing": True, "target_folder_name": "Techno"}),
    ("text", "Plan ready."),
]


class MiniDiscogs:
    """Just enough of the Discogs API, over MockTransport, to serve a sync,
    a scan search, an add and a folder move for two accounts. Logs every
    request with the Authorization it carried."""

    def __init__(self):
        self.accounts = {
            "Marker " + ALICE: ("alice_dj", *alice_collection()),
            "Marker " + BOB: ("bob_digs", *bob_collection()),
        }
        self.log: list[tuple[str, str, str]] = []  # (authorization, method, path)

    def handler(self, request: httpx.Request) -> httpx.Response:
        authorization = request.headers.get("authorization", "")
        path, method = request.url.path, request.method
        self.log.append((authorization, method, path))
        username, instances, details = self.accounts[authorization]

        if path == "/oauth/identity":
            return httpx.Response(200, json=payloads.identity(username))
        if path == f"/users/{username}/collection/folders":
            return httpx.Response(200, json={"folders": payloads.folders()})
        if path == f"/users/{username}/collection/value":
            return httpx.Response(200, json=payloads.collection_value())
        if path == f"/users/{username}/collection/folders/0/releases":
            return httpx.Response(
                200, json=payloads.collection_page(instances, page=1, pages=1)
            )
        if path == "/database/search":
            return httpx.Response(
                # 031: the record that was read (EVIDENCE) — a result with
                # another title is no longer taken as the match
                200, json=payloads.search_page(
                    [payloads.search_result(301, title="Some Artist - Some Title")]
                )
            )
        release = re.fullmatch(r"/releases/(\d+)", path)
        if release:
            return httpx.Response(200, json=details[int(release.group(1))])
        owned = re.fullmatch(rf"/users/{username}/collection/releases/(\d+)", path)
        if owned:
            rid = int(owned.group(1))
            return httpx.Response(
                200, json={"releases": [i for i in instances if i["id"] == rid]}
            )
        add = re.fullmatch(
            rf"/users/{username}/collection/folders/(\d+)/releases/(\d+)", path
        )
        if add and method == "POST":
            return httpx.Response(
                201,
                json=payloads.add_instance_response(
                    90001, int(add.group(2)), int(add.group(1))
                ),
            )
        if "/instances/" in path and method == "POST":
            return httpx.Response(204)
        raise AssertionError(f"unscripted request: {method} {path}")


def _real_client_factory(discogs: MiniDiscogs):
    def factory(settings, *, auth, budget, notify):
        return DiscogsClient(
            settings,
            governor=RateLimitGovernor(
                floor=0, notify=notify, sleep_fn=lambda _d: None, budget=budget
            ),
            transport=httpx.MockTransport(discogs.handler),
            auth=auth,
        )

    return factory


def _registry(settings, tmp_path, discogs, llm, llm_handle_factory=None):
    auths = {user: MarkerAuth(user) for user in (ALICE, BOB)}
    registry = ContextRegistry(
        settings.model_copy(update={"users_dir": tmp_path / "users"}),
        lambda: llm,
        directory=StaticDirectory(
            {
                ALICE: UserProfile(ALICE, auths[ALICE], 1),
                BOB: UserProfile(BOB, auths[BOB], 3),
            }
        ),
        llm_handle_factory=llm_handle_factory,
        client_factory=_real_client_factory(discogs),
        clock=fixed_clock,
    )
    return registry, auths


def _sync(context, client):
    assert client.post("/api/sync").status_code == 202
    context.sync_runner.join(timeout=20)
    assert client.get("/api/collection/status").json()["sync"]["state"] == "complete"


def test_a_users_credential_strategy_signs_every_request_of_every_flow(
    settings, tmp_path
):
    discogs = MiniDiscogs()
    llm = DualStubLLM(vision_script=[EVIDENCE], chat_script=list(MOVE_SCRIPT))
    registry, auths = _registry(settings, tmp_path, discogs, llm)
    alice_ctx, bob_ctx = registry.get(ALICE), registry.get(BOB)
    alice, bob = TestClient(alice_ctx.web_app()), TestClient(bob_ctx.web_app())

    # Alice: sync → scan → add → chat → propose → confirm (a real move)
    _sync(alice_ctx, alice)
    scan = alice.post(
        "/api/scan", files={"photo": ("r.jpg", b"fake-jpeg", "image/jpeg")}
    ).json()
    added = alice.post(
        "/api/add",
        json={"scan_id": scan["scan_id"], "release_id": 301, "confirm_duplicate": False},
    )
    assert added.json()["status"] == "added"
    plan = alice.post("/api/chat", json={"text": "move Jazz Cat to Techno"}).json()[
        "pending_plan"
    ]
    done = alice.post("/api/chat/plan/confirm", json={"plan_id": plan["plan_id"]})
    assert [m["result"] for m in done.json()["moves"]] == ["ok"]
    # Bob: a sync of his own
    _sync(bob_ctx, bob)

    by_auth: dict[str, list[tuple[str, str]]] = {}
    for authorization, method, path in discogs.log:
        by_auth.setdefault(authorization, []).append((method, path))
    assert set(by_auth) == {"Marker " + ALICE, "Marker " + BOB}  # nothing unsigned

    alice_paths = [path for _m, path in by_auth["Marker " + ALICE]]
    bob_paths = [path for _m, path in by_auth["Marker " + BOB]]
    # every flow of Alice's reached Discogs with HER credential…
    for expected in (
        "/oauth/identity",  # activation + sync
        "/users/alice_dj/collection/folders",  # folder list
        "/users/alice_dj/collection/folders/0/releases",  # sync pages
        "/releases/101",  # sync enrichment
        "/database/search",  # scan search
        "/users/alice_dj/collection/folders/1/releases/301",  # add
        "/users/alice_dj/collection/releases/103",  # move re-validation
    ):
        assert expected in alice_paths, expected
    assert any("/instances/" in path for path in alice_paths)  # the move itself
    # …and never touched Bob's account, nor Bob hers
    assert not any("bob_digs" in path for path in alice_paths)
    assert not any("alice_dj" in path for path in bob_paths)
    # the strategy ran once per request, like a per-request signer must
    assert auths[ALICE].signed == len(alice_paths)
    assert auths[BOB].signed == len(bob_paths)
    # nothing in this deployment used the owner's personal token
    assert all("Discogs token=" not in a for a, _m, _p in discogs.log)


class RecordingHandle:
    """What a metering wrapper will look like: same call surface, observes
    every call, forwards unchanged."""

    def __init__(self, inner):
        self.inner = inner
        self.calls: list[dict] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.calls.append(kwargs)
        return self.inner.chat.completions.create(**kwargs)


def test_a_wrapped_llm_handle_observes_all_of_one_users_calls_and_no_one_elses(
    settings, tmp_path
):
    discogs = MiniDiscogs()
    llm = DualStubLLM(
        vision_script=[EVIDENCE, EVIDENCE],
        chat_script=[
            ("tool", "snapshot_status", {}),
            ("text", "Alice's answer"),
            ("text", "Bob's answer"),
        ],
    )
    handles: dict[str, RecordingHandle] = {}

    def handle_factory(user_id, client):
        if user_id != ALICE:
            return client
        handles[user_id] = RecordingHandle(client)
        return handles[user_id]

    registry, _auths = _registry(
        settings, tmp_path, discogs, llm, llm_handle_factory=handle_factory
    )
    alice_ctx, bob_ctx = registry.get(ALICE), registry.get(BOB)
    alice, bob = TestClient(alice_ctx.web_app()), TestClient(bob_ctx.web_app())
    for context in (alice_ctx, bob_ctx):
        context.store.save(make_snapshot([make_record(1, release_id=101)]))

    # Alice: one chat turn (two LLM calls: a tool call, then the answer)
    # and one photo extraction
    assert alice.post("/api/chat", json={"text": "status?"}).json()["reply"] == (
        "Alice's answer"
    )
    assert alice.post(
        "/api/scan", files={"photo": ("r.jpg", b"fake-jpeg", "image/jpeg")}
    ).status_code == 200
    alice_calls = len(llm.requests)
    # Bob: one chat turn and one photo extraction, unwrapped
    assert bob.post("/api/chat", json={"text": "hello"}).json()["reply"] == "Bob's answer"
    assert bob.post(
        "/api/scan", files={"photo": ("r.jpg", b"fake-jpeg", "image/jpeg")}
    ).status_code == 200

    recorder = handles[ALICE]
    assert alice_calls == 3
    assert len(llm.requests) == 5
    # the wrapper saw 100% of Alice's calls — chat AND vision — unchanged…
    assert recorder.calls == llm.requests[:alice_calls]
    assert sum("response_format" in call for call in recorder.calls) == 1
    # …and none of Bob's
    assert bob_ctx.llm is llm
    assert alice_ctx.llm is recorder


def test_default_handle_sends_exactly_what_a_directly_composed_app_sends(
    settings, tmp_path
):
    """FR-017: with no wrapper, the LLM calls are the calls made today."""
    script = [("tool", "snapshot_status", {}), ("text", "You own one record.")]
    snapshot = make_snapshot([make_record(1, release_id=101)])

    # (a) pre-029 composition
    direct_settings = settings.model_copy(
        update={
            "snapshot_path": tmp_path / "direct" / "snapshot.json",
            "scan_journal_dir": tmp_path / "direct" / "scan-sessions",
        }
    )
    direct_client, *_rest, direct_chat_llm = make_web_client(
        direct_settings,
        SnapshotStore(direct_settings.snapshot_path),
        vision_script=[EVIDENCE],
        chat_script=list(script),
        snapshot=snapshot,
    )
    # (b) a non-implicit user's context with the default handle
    discogs = MiniDiscogs()
    llm = DualStubLLM(vision_script=[EVIDENCE], chat_script=list(script))
    registry, _auths = _registry(settings, tmp_path, discogs, llm)
    context = registry.get(ALICE)
    context_client = TestClient(context.web_app())
    context.store.save(snapshot)
    assert context.llm is llm

    for client in (direct_client, context_client):
        assert client.post("/api/chat", json={"text": "how many?"}).status_code == 200

    def wire(requests):
        return json.dumps(requests, default=str, sort_keys=True)

    assert len(llm.requests) == len(direct_chat_llm.requests) == 2
    assert wire(llm.requests) == wire(direct_chat_llm.requests)
