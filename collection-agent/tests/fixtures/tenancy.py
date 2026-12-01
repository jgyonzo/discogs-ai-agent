"""Two-user test harness for the tenancy seam (029 T011).

Builds a ContextRegistry over two non-implicit users — distinct fake
Discogs accounts, distinct collections, distinct scan target folders,
distinct credential markers, distinct LLM stubs — plus the implicit local
user, all in one process. No network, no real sleeping.

Every path is under the caller's tmp_path: the users root is ALWAYS
overridden here, because its default lives under the real component data/
directory.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from types import SimpleNamespace
from typing import Any

import httpx
from fastapi.testclient import TestClient

from collection_agent.tenancy.context import UserProfile
from collection_agent.tenancy.ids import LOCAL_USER_ID
from collection_agent.tenancy.registry import ContextRegistry

from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.fake_client import FakeDiscogsClient
from tests.integration.test_agent_loop import StubLLM
from tests.unit.test_scan_vision import StubVisionLLM

ALICE = "u-alice"
BOB = "u-bob"
USERNAMES = {ALICE: "alice_dj", BOB: "bob_digs", LOCAL_USER_ID: "test_user"}
# both exist in the fixture folders payload (0=All, 1=Uncategorized, 3=Techno)
TARGET_FOLDERS = {ALICE: 1, BOB: 3}


def fixed_clock() -> datetime:
    return datetime(2026, 11, 23, 12, 0, 0, tzinfo=timezone.utc)


class MarkerAuth(httpx.Auth):
    """A per-user credential strategy for tests: tags the user it belongs
    to and stamps a recognizable Authorization value."""

    def __init__(self, user: str):
        self.user = user
        self.signed = 0

    def auth_flow(self, request):
        self.signed += 1
        request.headers["Authorization"] = f"Marker {self.user}"
        yield request


class DualStubLLM:
    """One OpenAI-shaped client serving BOTH call shapes, as the real
    client does: vision extraction (`response_format` present) and chat
    turns. Each side replays its own script via the existing stubs."""

    def __init__(self, vision_script=(), chat_script=()):
        self.vision = StubVisionLLM(list(vision_script))
        self.chat_stub = StubLLM(list(chat_script))
        self.requests: list[dict[str, Any]] = []
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        if "response_format" in kwargs:
            return self.vision._create(**kwargs)
        return self.chat_stub._create(**kwargs)


class StaticDirectory:
    """User directory over a fixed dict; records every lookup."""

    def __init__(self, profiles: dict[str, UserProfile]):
        self.profiles = dict(profiles)
        self.lookups: list[str] = []

    def profile(self, user_id: str) -> UserProfile | None:
        self.lookups.append(user_id)
        return self.profiles.get(user_id)


def alice_collection():
    """5 instances over releases 101–104 (the suite's default collection)."""
    return payloads.default_collection()


def bob_collection():
    """3 instances over releases 201–203 — disjoint from Alice's."""
    instances = [
        payloads.instance(9101, 201, "Bob Record One", "Bob Artist", folder_id=3),
        payloads.instance(9102, 202, "Bob Record Two", "Bob Artist", folder_id=3),
        payloads.instance(9103, 203, "Bob Record Three", "Other Bob", folder_id=1),
    ]
    details = {rid: payloads.release_detail(rid) for rid in (201, 202, 203)}
    return instances, details


@dataclass
class TwoUsers:
    registry: ContextRegistry
    directory: StaticDirectory
    fakes: dict[str, FakeDiscogsClient]
    llms: dict[str, DualStubLLM]
    auths: dict[str, MarkerAuth]
    shared_llm: Any
    settings: Any
    # (user, settings, auth, budget, notify) per client the registry built
    client_calls: list[tuple] = field(default_factory=list)
    llm_factory_calls: list[int] = field(default_factory=list)

    def context(self, user: str):
        if user == LOCAL_USER_ID:
            return self.registry.local()
        return self.registry.get(user)

    def client(self, user: str) -> TestClient:
        return TestClient(self.context(user).web_app())


def make_two_users(
    settings,
    tmp_path,
    *,
    vision: dict[str, list] | None = None,
    chat: dict[str, list] | None = None,
    run_sync_fn=None,
    target_folders: dict[str, int] | None = None,
    per_user_llm: bool = True,
    fakes: dict[str, Any] | None = None,
    notify=None,
) -> TwoUsers:
    """`vision` / `chat`: per-user scripts for the per-user LLM stubs.
    `per_user_llm=False` leaves the default handle (every context gets the
    shared process client). `fakes` overrides a user's Discogs client."""
    deployment = settings.model_copy(update={"users_dir": tmp_path / "users"})
    folders = {**TARGET_FOLDERS, **(target_folders or {})}
    auths = {user: MarkerAuth(user) for user in (ALICE, BOB)}
    directory = StaticDirectory(
        {
            user: UserProfile(
                user_id=user,
                discogs_auth=auths[user],
                scan_target_folder_id=folders[user],
            )
            for user in (ALICE, BOB)
        }
    )
    a_instances, a_details = alice_collection()
    b_instances, b_details = bob_collection()
    clients: dict[str, Any] = {
        ALICE: FakeDiscogsClient(
            instances=a_instances, details=a_details, username=USERNAMES[ALICE]
        ),
        BOB: FakeDiscogsClient(
            instances=b_instances, details=b_details, username=USERNAMES[BOB]
        ),
        LOCAL_USER_ID: FakeDiscogsClient(username=USERNAMES[LOCAL_USER_ID]),
    }
    clients.update(fakes or {})
    llms = {
        user: DualStubLLM(
            vision_script=(vision or {}).get(user, ()),
            chat_script=(chat or {}).get(user, ()),
        )
        for user in (ALICE, BOB, LOCAL_USER_ID)
    }
    shared_llm = DualStubLLM()
    client_calls: list[tuple] = []
    llm_factory_calls: list[int] = []

    def client_factory(user_settings, *, auth, budget, notify):
        user = auth.user if auth is not None else LOCAL_USER_ID
        client_calls.append((user, user_settings, auth, budget, notify))
        return clients[user]

    def llm_client_factory():
        llm_factory_calls.append(1)
        return shared_llm

    registry = ContextRegistry(
        deployment,
        llm_client_factory,
        directory=directory,
        llm_handle_factory=(lambda user, _client: llms[user]) if per_user_llm else None,
        client_factory=client_factory,
        run_sync_fn=run_sync_fn,
        notify=notify,
        clock=fixed_clock,
    )
    return TwoUsers(
        registry=registry,
        directory=directory,
        fakes=clients,
        llms=llms,
        auths=auths,
        shared_llm=shared_llm,
        settings=deployment,
        client_calls=client_calls,
        llm_factory_calls=llm_factory_calls,
    )
