"""029 T007 — Discogs credential strategy + injectable budget (research R4;
amendment-017-discogs-consumption-5 §1, §4).

The Authorization header is produced by an `httpx.Auth` strategy. One
strategy ships (the personal access token, built in client.py from the
settings token); another one is a substitution at construction, never a
change to request-issuing code.
"""

from __future__ import annotations

import httpx
import pytest

from collection_agent.discogs.client import DiscogsAuthError, DiscogsClient
from collection_agent.discogs.ratelimit import RateBudget, RateLimitGovernor

TOKEN = "test-token-not-real"
OTHER = "OAuth other-user-credential-not-real"


class MarkerAuth(httpx.Auth):
    """A second strategy, test-only: stamps its own Authorization and
    counts the requests it signed (per request, like an OAuth signer)."""

    def __init__(self, value: str):
        self.value = value
        self.signed = 0

    def auth_flow(self, request):
        self.signed += 1
        request.headers["Authorization"] = self.value
        yield request


def _recording_transport(seen, status=200):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if request.url.host != "api.discogs.com":
            return httpx.Response(
                status, headers={"content-type": "image/jpeg"}, content=b"jpg"
            )
        return httpx.Response(status, json={"username": "u", "folders": []})

    return httpx.MockTransport(handler)


def test_injected_strategy_signs_every_request_and_the_settings_token_is_unused(
    settings,
):
    seen: list[httpx.Request] = []
    auth = MarkerAuth(OTHER)
    client = DiscogsClient(settings, transport=_recording_transport(seen), auth=auth)

    client.get_identity()
    client.get_folders("u")
    client.search_releases({"q": "x", "per_page": 5})
    client.download_image("https://i.discogs.com/a.jpg")

    assert [r.headers["authorization"] for r in seen] == [OTHER] * 4
    assert auth.signed == 4
    assert all(TOKEN not in str(r.headers) for r in seen)
    # the strategy changes the credential only: UA and Accept are untouched
    assert all(r.headers["user-agent"] == settings.user_agent for r in seen)
    assert seen[0].headers["accept"] == "application/vnd.discogs.v2.discogs+json"


def test_default_strategy_is_the_personal_token_on_every_request(settings):
    seen: list[httpx.Request] = []
    client = DiscogsClient(settings, transport=_recording_transport(seen))

    client.get_identity()
    client.download_image("https://i.discogs.com/a.jpg")

    assert [r.headers["authorization"] for r in seen] == [
        f"Discogs token={TOKEN}"
    ] * 2


def test_no_token_and_no_strategy_fails_at_construction_and_sends_nothing(settings):
    seen: list[httpx.Request] = []
    tokenless = settings.model_copy(update={"discogs_user_token": None})

    with pytest.raises(DiscogsAuthError) as excinfo:
        DiscogsClient(tokenless, transport=_recording_transport(seen))

    assert seen == []
    assert "credential" in str(excinfo.value).lower()


def test_a_strategy_makes_a_tokenless_settings_view_usable(settings):
    seen: list[httpx.Request] = []
    tokenless = settings.model_copy(update={"discogs_user_token": None})
    client = DiscogsClient(
        tokenless, transport=_recording_transport(seen), auth=MarkerAuth(OTHER)
    )

    assert client.get_identity() == {"username": "u", "folders": []}
    assert seen[0].headers["authorization"] == OTHER


def test_injected_budget_reaches_the_clients_governor(settings):
    budget = RateBudget()
    a = DiscogsClient(settings, transport=_recording_transport([]), budget=budget)
    b = DiscogsClient(settings, transport=_recording_transport([]), budget=budget)
    lone = DiscogsClient(settings, transport=_recording_transport([]))

    assert a.governor.budget is budget
    assert b.governor.budget is budget
    assert lone.governor.budget is not budget
    assert a.governor is not b.governor  # governors (and notices) stay per client


def test_an_explicit_governor_wins_over_a_budget(settings):
    governor = RateLimitGovernor(floor=0, sleep_fn=lambda _s: None)
    client = DiscogsClient(
        settings,
        governor=governor,
        transport=_recording_transport([]),
        budget=RateBudget(),
    )
    assert client.governor is governor


def test_notify_stays_with_the_client_that_waits(settings):
    budget = RateBudget()
    low = {"X-Discogs-Ratelimit": "60", "X-Discogs-Ratelimit-Remaining": "0"}

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers=low, json={"username": "u"})

    a_notices: list[str] = []
    b_notices: list[str] = []
    a = DiscogsClient(
        settings,
        notify=a_notices.append,
        transport=httpx.MockTransport(handler),
        budget=budget,
    )
    b = DiscogsClient(
        settings,
        notify=b_notices.append,
        transport=httpx.MockTransport(handler),
        budget=budget,
    )
    for client in (a, b):
        client.governor._sleep = lambda _d: None

    a.get_identity()  # reports remaining=0
    b.get_identity()  # B paces on A's report

    assert a_notices == []
    assert len(b_notices) == 1 and "pacing" in b_notices[0]


@pytest.mark.parametrize("use_strategy", [False, True])
def test_auth_error_carries_no_credential_material(settings, use_strategy):
    kwargs = {"auth": MarkerAuth(OTHER)} if use_strategy else {}
    client = DiscogsClient(
        settings,
        transport=httpx.MockTransport(lambda r: httpx.Response(401, json={})),
        **kwargs,
    )
    with pytest.raises(DiscogsAuthError) as excinfo:
        client.get_identity()
    assert TOKEN not in str(excinfo.value)
    assert OTHER not in str(excinfo.value)


def test_personal_token_strategy_never_reveals_the_token_in_repr(settings):
    client = DiscogsClient(settings, transport=_recording_transport([]))
    assert TOKEN not in repr(client._http.auth)
    assert TOKEN not in str(client._http.auth)
