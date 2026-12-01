"""029 T028 — every user's Discogs traffic paces against ONE budget
(spec US4, FR-015/FR-016, SC-007; contracts/user-context.md §7 invariant 6;
amendment-017-discogs-consumption-5 §4).

REAL DiscogsClient instances over httpx.MockTransport, built through the
registry's client factory seam with an injected sleep — no fake client, no
real sleeping.
"""

from __future__ import annotations

import threading

import httpx
import pytest

from collection_agent.discogs.client import DiscogsClient
from collection_agent.discogs.ratelimit import RateBudget, RateLimitGovernor
from collection_agent.tenancy.context import UserProfile
from collection_agent.tenancy.ids import LOCAL_USER_ID
from collection_agent.tenancy.registry import ContextRegistry

from tests.fixtures.tenancy import ALICE, BOB, MarkerAuth, StaticDirectory

FLOOR = 2


class Wire:
    """A scripted Discogs endpoint shared by every client: answers
    identity/folders, reports whatever `remaining` it is told to, and logs
    each request with the user it was signed for."""

    def __init__(self):
        self.lock = threading.Lock()
        self.remaining = 50
        self.status = 200
        self.requests: list[tuple[str, str]] = []  # (user, path)
        self.on_request = None

    def handler(self, request: httpx.Request) -> httpx.Response:
        auth = request.headers.get("authorization", "")
        user = auth.removeprefix("Marker ") if auth.startswith("Marker ") else LOCAL_USER_ID
        with self.lock:
            self.requests.append((user, request.url.path))
            status, remaining = self.status, self.remaining
        if self.on_request is not None:
            self.on_request(user, request)
        if status == 429:
            return httpx.Response(429, json={})
        headers = {
            "X-Discogs-Ratelimit": "60",
            "X-Discogs-Ratelimit-Remaining": str(remaining),
        }
        if request.url.path == "/oauth/identity":
            return httpx.Response(200, headers=headers, json={"username": f"name-{user}"})
        return httpx.Response(
            200,
            headers=headers,
            json={"folders": [{"id": 1, "name": "Uncategorized"}], "results": []},
        )


class Harness:
    def __init__(self, settings, tmp_path, clock=None):
        self.wire = Wire()
        self.sleeps: list[tuple[str, float]] = []  # (user, delay)
        self.notices: list[tuple[str, str]] = []  # (user, message)
        self.clients: list[tuple[str, DiscogsClient]] = []
        self.on_sleep = None
        auths = {user: MarkerAuth(user) for user in (ALICE, BOB)}
        budget = RateBudget(clock_fn=clock) if clock is not None else None

        def client_factory(user_settings, *, auth, budget, notify):
            user = auth.user if auth is not None else LOCAL_USER_ID

            def sleep(delay: float) -> None:
                self.sleeps.append((user, delay))
                if self.on_sleep is not None:
                    self.on_sleep(user, delay)

            client = DiscogsClient(
                user_settings,
                governor=RateLimitGovernor(
                    floor=FLOOR,
                    notify=lambda message: self.notices.append((user, message)),
                    sleep_fn=sleep,
                    rand_fn=lambda: 1.0,
                    budget=budget,
                ),
                transport=httpx.MockTransport(self.wire.handler),
                auth=auth,
            )
            self.clients.append((user, client))
            return client

        self.registry = ContextRegistry(
            settings.model_copy(update={"users_dir": tmp_path / "users"}),
            lambda: object(),
            directory=StaticDirectory(
                {user: UserProfile(user, auths[user], 1) for user in (ALICE, BOB)}
            ),
            client_factory=client_factory,
            budget=budget,
        )

    def context(self, user):
        return self.registry.local() if user == LOCAL_USER_ID else self.registry.get(user)


def test_every_client_a_context_hands_out_shares_the_registry_budget(
    settings, tmp_path
):
    h = Harness(settings, tmp_path)
    for user in (ALICE, BOB, LOCAL_USER_ID):
        context = h.context(user)
        context.web_app()  # activation + the long-lived client
        # the three other places the runtime builds a client for this user
        context.sync_runner._client_factory().close()  # background sync
        context.web_chat._client_factory().close()  # confirmed-plan execution
        context.new_discogs_client().close()  # folder-move proposal (same factory)

    assert len(h.clients) == 12
    assert {client.governor.budget for _user, client in h.clients} == {
        h.registry.budget
    }
    # one governor per client: notices and sleeps stay per caller
    assert len({id(client.governor) for _user, client in h.clients}) == 12
    # and every request was signed for the right user
    assert {user for user, _path in h.wire.requests} == {ALICE, BOB, LOCAL_USER_ID}


def test_a_low_budget_reported_to_one_user_paces_the_other(settings, tmp_path):
    h = Harness(settings, tmp_path)
    alice, bob = h.context(ALICE).client, h.context(BOB).client

    h.wire.remaining = 1
    alice.get_folders("a")  # Alice's response reports remaining=1
    assert h.sleeps == []

    bob.get_folders("b")  # Bob has never been told anything — still paces
    assert h.sleeps == [(BOB, pytest.approx(2.0))]
    # the notice went to the client that waited, not to the one that reported
    assert h.notices == [(BOB, "rate limit budget low (1/60); pacing 2.0s…")]

    h.wire.remaining = 40
    bob.get_folders("b")  # paced once more (still low), then reports 40
    alice.get_folders("a")  # budget recovered: nobody waits
    assert [user for user, _ in h.sleeps] == [BOB, BOB]


def test_a_429_for_one_user_holds_back_the_other_during_the_backoff(
    settings, tmp_path
):
    now = [1000.0]
    h = Harness(settings, tmp_path, clock=lambda: now[0])
    alice, bob = h.context(ALICE).client, h.context(BOB).client
    bob_done: list[int] = []

    def on_sleep(user: str, delay: float) -> None:
        # 0.5s into ALICE's backoff, Bob issues a request
        if user == ALICE and not bob_done:
            bob_done.append(1)
            now[0] += 0.5
            h.wire.status = 200
            bob.get_folders("b")
            now[0] += delay - 0.5

    h.on_sleep = on_sleep
    h.wire.status = 429
    alice.get_folders("a")  # 429 → backoff → retried successfully

    assert h.sleeps == [
        (ALICE, pytest.approx(2.0)),  # Alice's backoff…
        (BOB, pytest.approx(1.5)),  # …and Bob waiting out the rest of it
    ]
    assert any(user == BOB and "throttling" in message for user, message in h.notices)
    # after the backoff nobody waits
    before = len(h.sleeps)
    bob.get_folders("b")
    alice.get_folders("a")
    assert len(h.sleeps) == before


def test_sequential_interleaving_never_sends_unpaced_once_the_budget_is_low(
    settings, tmp_path
):
    h = Harness(settings, tmp_path)
    alice, bob = h.context(ALICE).client, h.context(BOB).client
    h.wire.remaining = 10
    alice.get_folders("a")
    bob.get_folders("b")
    assert h.sleeps == []

    h.wire.remaining = FLOOR  # at the floor from now on
    alice.get_folders("a")  # reports the low budget
    for client, user in ((bob, BOB), (alice, ALICE), (bob, BOB), (alice, ALICE)):
        sleeps_before = len(h.sleeps)
        client.get_folders("x")
        assert h.sleeps[sleeps_before:] == [(user, pytest.approx(1.0))]


def test_concurrent_contexts_respect_the_shared_floor(settings, tmp_path):
    """SC-007 under real concurrency. Eight clients (four per user) warm
    up, then the wire starts reporting a budget at the floor. From then on
    a thread may release at most ONE more unpaced request (the documented
    burst bound: no response had told it yet); every request after that is
    preceded by a pacing sleep."""
    h = Harness(settings, tmp_path)
    warmup, after = 10, 30
    slept = threading.local()
    low = threading.Event()
    unpaced_after_low: dict[int, int] = {}
    paced_after_low: dict[int, int] = {}
    lock = threading.Lock()

    def on_sleep(user: str, delay: float) -> None:
        slept.flag = True

    def on_request(user: str, request: httpx.Request) -> None:
        ident = threading.get_ident()
        was_paced = getattr(slept, "flag", False)
        slept.flag = False
        if low.is_set():
            with lock:
                bucket = paced_after_low if was_paced else unpaced_after_low
                bucket[ident] = bucket.get(ident, 0) + 1

    h.on_sleep = on_sleep
    h.wire.on_request = on_request
    clients = [h.context(ALICE).new_discogs_client() for _ in range(4)] + [
        h.context(BOB).new_discogs_client() for _ in range(4)
    ]

    def go_low() -> None:  # runs once, when every thread finished warming up
        with h.wire.lock:
            h.wire.remaining = FLOOR
        low.set()

    start = threading.Barrier(len(clients))
    warmed = threading.Barrier(len(clients), action=go_low)
    errors: list[BaseException] = []
    idents: list[int] = []

    def worker(client: DiscogsClient) -> None:
        try:
            idents.append(threading.get_ident())
            start.wait(timeout=30)
            for _ in range(warmup):
                client.get_folders("x")
            warmed.wait(timeout=30)
            for _ in range(after):
                client.get_folders("x")
        except BaseException as exc:  # noqa: BLE001 — surfaced below
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(client,)) for client in clients]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=60)

    assert not any(t.is_alive() for t in threads), "deadlock"
    assert errors == []
    assert len(idents) == len(clients)
    for ident in idents:
        unpaced = unpaced_after_low.get(ident, 0)
        paced = paced_after_low.get(ident, 0)
        assert unpaced <= 1, (unpaced, paced)
        assert unpaced + paced == after
    # nothing paced during the warm-up: the budget was comfortable then
    assert len(h.sleeps) == sum(paced_after_low.values())
    assert {user for user, _ in h.sleeps} == {ALICE, BOB}


def test_local_context_sync_and_scan_share_one_budget(settings, tmp_path):
    """US4 scenario 4 — the single local user: the background sync's client
    and the serving client pace against the same numbers."""
    h = Harness(settings, tmp_path)
    local = h.context(LOCAL_USER_ID)
    local.web_app()
    serving = local.client
    sync_client = local.sync_runner._client_factory()

    h.wire.remaining = 0
    sync_client.get_folders("me")  # the sync's response reports remaining=0
    serving.search_releases({"q": "x", "per_page": 5})  # the scan paces

    assert h.sleeps == [(LOCAL_USER_ID, pytest.approx(3.0))]
    assert serving.governor.budget is sync_client.governor.budget
    assert serving.governor is not sync_client.governor
