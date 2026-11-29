"""029 T003 — characterization, written BEFORE any source change.

Pins the Discogs request as it goes on the wire and the single-thread
pacing/backoff sleep sequences. 029 moves the Authorization header into a
credential strategy and the governor's state into a shareable budget; a
client or governor built the pre-029 way must behave exactly like this.
"""

from __future__ import annotations

import httpx
import pytest

from collection_agent.discogs.client import DiscogsClient
from collection_agent.discogs.ratelimit import RateLimitGovernor

TOKEN = "test-token-not-real"


def _client(settings, handler, governor=None):
    return DiscogsClient(
        settings,
        governor=governor or RateLimitGovernor(floor=0, sleep_fn=lambda _s: None),
        transport=httpx.MockTransport(handler),
    )


def test_request_headers_on_the_wire(settings):
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json={"username": "test_user"})

    _client(settings, handler).get_identity()

    (request,) = seen
    assert request.headers["authorization"] == f"Discogs token={TOKEN}"
    assert request.headers["user-agent"] == settings.user_agent
    assert request.headers["accept"] == "application/vnd.discogs.v2.discogs+json"
    assert str(request.url) == f"{settings.discogs_base_url}/oauth/identity"


def test_every_request_carries_the_same_authorization(settings):
    auths: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        auths.append(request.headers["authorization"])
        return httpx.Response(200, json={"folders": [], "username": "u"})

    client = _client(settings, handler)
    client.get_identity()
    client.get_folders("u")
    client.get_release(1)
    assert auths == [f"Discogs token={TOKEN}"] * 3


def test_pacing_sleep_sequence_single_thread(settings):
    remaining = iter(["1", "1", "40"])

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            headers={
                "X-Discogs-Ratelimit": "60",
                "X-Discogs-Ratelimit-Remaining": next(remaining),
            },
            json={"folders": []},
        )

    sleeps: list[float] = []
    notices: list[str] = []
    governor = RateLimitGovernor(
        floor=2, notify=notices.append, sleep_fn=sleeps.append
    )
    client = _client(settings, handler, governor)
    client.get_folders("u")  # no signal yet: no pacing
    client.get_folders("u")  # remaining=1 <= floor: pace 2 slots
    client.get_folders("u")  # still 1: pace again

    assert sleeps == [pytest.approx(2.0), pytest.approx(2.0)]
    assert notices == [
        "rate limit budget low (1/60); pacing 2.0s…",
        "rate limit budget low (1/60); pacing 2.0s…",
    ]
    assert (governor.limit, governor.remaining) == (60, 40)


def test_429_backoff_sleep_sequence_single_thread(settings):
    statuses = iter([429, 429, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        status = next(statuses)
        if status == 429:
            return httpx.Response(429, json={})
        return httpx.Response(
            200,
            headers={
                "X-Discogs-Ratelimit": "60",
                "X-Discogs-Ratelimit-Remaining": "59",
            },
            json={"username": "u"},
        )

    sleeps: list[float] = []
    notices: list[str] = []
    governor = RateLimitGovernor(
        floor=2, notify=notices.append, sleep_fn=sleeps.append, rand_fn=lambda: 1.0
    )
    _client(settings, handler, governor).get_identity()

    # OBSERVED pre-029 behavior, pinned as-is: every response — the 429
    # included — passes through after_response(), which resets the
    # consecutive-429 counter, so back-to-back 429s each sleep the BASE
    # delay instead of escalating. Recorded as a pre-existing finding in
    # tasks.md "Task notes"; 029 must not change it silently.
    assert sleeps == [pytest.approx(2.0), pytest.approx(2.0)]
    assert notices == [
        "throttled by Discogs (429), continuing in 2.0s…",
        "throttled by Discogs (429), continuing in 2.0s…",
    ]
    assert governor.remaining == 59


def test_5xx_retry_sleep_sequence_single_thread(settings):
    statuses = iter([503, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(next(statuses), json={"username": "u"})

    sleeps: list[float] = []
    governor = RateLimitGovernor(
        floor=2, sleep_fn=sleeps.append, rand_fn=lambda: 0.0
    )
    _client(settings, handler, governor).get_identity()

    assert sleeps == [pytest.approx(1.0)]  # base 2s, jitter floor 0.5x


def test_backoff_counter_resets_after_a_response(settings):
    statuses = iter([429, 200, 429, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(next(statuses), json={"username": "u"})

    sleeps: list[float] = []
    governor = RateLimitGovernor(
        floor=2, sleep_fn=sleeps.append, rand_fn=lambda: 1.0
    )
    client = _client(settings, handler, governor)
    client.get_identity()
    client.get_identity()

    assert sleeps == [pytest.approx(2.0), pytest.approx(2.0)]


def test_headerless_response_leaves_the_budget_unchanged(settings):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/oauth/identity":
            return httpx.Response(
                200,
                headers={
                    "X-Discogs-Ratelimit": "60",
                    "X-Discogs-Ratelimit-Remaining": "30",
                },
                json={"username": "u"},
            )
        # the image CDN sends no rate-limit headers
        return httpx.Response(
            200, headers={"content-type": "image/jpeg"}, content=b"jpg"
        )

    sleeps: list[float] = []
    governor = RateLimitGovernor(floor=2, sleep_fn=sleeps.append)
    client = _client(settings, handler, governor)
    client.get_identity()
    for _ in range(5):
        assert client.download_image("https://i.discogs.com/a.jpg") == b"jpg"

    assert (governor.limit, governor.remaining) == (60, 30)
    assert sleeps == []


def test_governor_without_signal_never_paces():
    sleeps: list[float] = []
    governor = RateLimitGovernor(floor=2, sleep_fn=sleeps.append)
    governor.before_request()
    assert sleeps == []
    assert (governor.limit, governor.remaining) == (None, None)
