"""Thin Discogs API client (contracts/discogs-consumption.md).

- Auth: an `Authorization` header ONLY (never query string — it leaks into
  logs), produced by the client's credential strategy — an `httpx.Auth`
  (029, amendment-017-discogs-consumption-5 §1). One strategy ships: the
  personal access token, `Discogs token=<token>`, built HERE from the
  settings token when no strategy is injected. A client with no credential
  at all fails at construction; it never sends an unauthenticated request.
  No credential ever appears in logs, exceptions, or the snapshot.
- Every request carries the settings-sourced User-Agent.
- Every request passes through the RateLimitGovernor (pacing + 429 backoff).
- Failure policy (§4): 401 → DiscogsAuthError (no retry); 404 → None where
  the contract says "kept without enrichment"; 5xx → up to 3 retries with
  backoff, then DiscogsServerError; 429 → backoff and retry (not a failure).

Only the endpoints listed in the consumption contract exist here.
"""

from __future__ import annotations

from collections.abc import Callable, Iterator
from typing import Any

import httpx

from collection_agent.discogs.ratelimit import RateBudget, RateLimitGovernor
from collection_agent.settings import Settings

MAX_5XX_RETRIES = 3
MAX_429_RETRIES = 8


class DiscogsError(Exception):
    """Base class; messages must never contain the token."""


class DiscogsAuthError(DiscogsError):
    pass


class DiscogsServerError(DiscogsError):
    pass


class PersonalTokenAuth(httpx.Auth):
    """The personal-access-token credential strategy: the same
    `Authorization: Discogs token=<token>` header on every request."""

    def __init__(self, token: str):
        self._header = f"Discogs token={token}"

    def auth_flow(self, request: httpx.Request):
        request.headers["Authorization"] = self._header
        yield request

    def __repr__(self) -> str:  # never reveal the token
        return "PersonalTokenAuth(***)"


class DiscogsClient:
    def __init__(
        self,
        settings: Settings,
        governor: RateLimitGovernor | None = None,
        notify: Callable[[str], None] | None = None,
        transport: httpx.BaseTransport | None = None,
        auth: httpx.Auth | None = None,
        budget: RateBudget | None = None,
    ):
        """`auth`: this client's credential strategy; None = the personal
        token from `settings`. `budget`: a shared rate budget for the
        governor this client creates (ignored when `governor` is given);
        None = a private budget, the pre-029 behavior."""
        self._settings = settings
        self.governor = governor or RateLimitGovernor(
            floor=settings.rate_limit_floor, notify=notify, budget=budget
        )
        if auth is None:
            if settings.discogs_user_token is None:
                raise DiscogsAuthError(
                    "No Discogs credential is configured for this client."
                )
            auth = PersonalTokenAuth(
                settings.discogs_user_token.get_secret_value()
            )
        self._http = httpx.Client(
            base_url=settings.discogs_base_url,
            headers={
                "User-Agent": settings.user_agent,
                "Accept": "application/vnd.discogs.v2.discogs+json",
            },
            auth=auth,
            timeout=30.0,
            transport=transport,
        )

    def close(self) -> None:
        self._http.close()

    # -- core request path ---------------------------------------------------

    def _request(self, method: str, path: str, **kwargs: Any) -> httpx.Response:
        retries_5xx = 0
        retries_429 = 0
        while True:
            self.governor.before_request()
            try:
                resp = self._http.request(method, path, **kwargs)
            except httpx.HTTPError as exc:
                # network-level failure: no token in message (httpx errors
                # carry the URL, and our auth travels in a header).
                raise DiscogsError(f"network error calling {method} {path}: {exc}") from None
            self.governor.after_response(resp.headers)

            if resp.status_code == 429:
                retries_429 += 1
                if retries_429 > MAX_429_RETRIES:
                    raise DiscogsServerError(
                        f"still throttled after {MAX_429_RETRIES} backoffs: {method} {path}"
                    )
                self.governor.on_429()
                continue
            if resp.status_code == 401:
                raise DiscogsAuthError(
                    "Discogs rejected the token (401). Regenerate it at "
                    "https://www.discogs.com/settings/developers and update .env."
                )
            if resp.status_code >= 500:
                retries_5xx += 1
                if retries_5xx > MAX_5XX_RETRIES:
                    raise DiscogsServerError(
                        f"Discogs 5xx after {MAX_5XX_RETRIES} retries: "
                        f"{method} {path} -> {resp.status_code}"
                    )
                self.governor.on_429()  # same bounded backoff behavior
                continue
            return resp

    def _get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        resp = self._request("GET", path, params=params)
        resp.raise_for_status()
        return resp.json()

    # -- read endpoints (sync) ------------------------------------------------

    def get_identity(self) -> dict[str, Any]:
        return self._get_json("/oauth/identity")

    def get_folders(self, username: str) -> list[dict[str, Any]]:
        data = self._get_json(f"/users/{username}/collection/folders")
        return data.get("folders", [])

    def iter_collection_pages(
        self, username: str, per_page: int = 100
    ) -> Iterator[dict[str, Any]]:
        """Yield raw page payloads from folder 0 (= All) until exhausted."""
        page = 1
        while True:
            data = self._get_json(
                f"/users/{username}/collection/folders/0/releases",
                params={"page": page, "per_page": per_page},
            )
            yield data
            pagination = data.get("pagination", {})
            if page >= int(pagination.get("pages", 1)):
                return
            page += 1

    def get_release(self, release_id: int) -> dict[str, Any] | None:
        """Release detail; None on 404 (caller records a warning)."""
        resp = self._request("GET", f"/releases/{release_id}")
        if resp.status_code == 404:
            return None
        resp.raise_for_status()
        return resp.json()

    def get_collection_value(self, username: str) -> dict[str, Any]:
        return self._get_json(f"/users/{username}/collection/value")

    def search_releases(self, params: dict[str, Any]) -> dict[str, Any]:
        """Release search (022 scan; amendment-017-discogs-consumption §1).

        Caller supplies one evidence rung's params (barcode= | catno=[+label=]
        | artist=+release_title= | q=) plus per_page; type=release is forced
        here so no rung can widen the search space.
        """
        return self._get_json(
            "/database/search", params={**params, "type": "release"}
        )

    def get_master_versions(
        self, master_id: int, per_page: int
    ) -> dict[str, Any]:
        """One page of a master's versions (026 on-demand "other pressings";
        amendment-017-discogs-consumption-4 §1). Called ONLY by the scan
        server's /api/master-versions on an explicit owner tap — never
        during identification, sync, eval, or replay. Exactly one governed
        request: page 1, caller-supplied per_page, no filters/sorts."""
        return self._get_json(
            f"/masters/{master_id}/versions",
            params={"page": 1, "per_page": per_page},
        )

    def download_image(self, uri: str) -> bytes | None:
        """Release-image binary (023 eval dataset; amendment-017-discogs-
        consumption-2 §2). `uri` is the absolute `images[].uri` URL — httpx
        sends absolute URLs as-is (base_url ignored), so the governed
        `_request` path, User-Agent, and retry policy all still apply; the
        image CDN sends no ratelimit headers and the governor ignores
        header-less responses. Returns None on 403/404 (expired signed URI)
        or a non-image payload — the caller records a failed download."""
        resp = self._request("GET", uri)
        if resp.status_code in (403, 404):
            return None
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "")
        if not content_type.startswith("image/"):
            return None
        return resp.content

    def get_release_instances(
        self, username: str, release_id: int
    ) -> list[dict[str, Any]]:
        """Instances of a release in the collection (US4 execute-time
        re-validation). Empty list when the release is no longer owned."""
        resp = self._request(
            "GET", f"/users/{username}/collection/releases/{release_id}"
        )
        if resp.status_code == 404:
            return []
        resp.raise_for_status()
        return resp.json().get("releases", [])

    # -- write endpoints (called ONLY by confirmed write paths: 017 US4's
    # execute_plan, 022's owner-confirmed /api/add) ----------------------------

    def add_to_collection(
        self, username: str, folder_id: int, release_id: int
    ) -> dict[str, Any]:
        """Add a release to a collection folder (022 scan; amendment-017-
        discogs-consumption §2). Returns the created-instance payload."""
        resp = self._request(
            "POST",
            f"/users/{username}/collection/folders/{folder_id}"
            f"/releases/{release_id}",
        )
        resp.raise_for_status()
        return resp.json()

    def create_folder(self, username: str, name: str) -> dict[str, Any]:
        resp = self._request(
            "POST", f"/users/{username}/collection/folders", json={"name": name}
        )
        resp.raise_for_status()
        return resp.json()

    def move_instance(
        self,
        username: str,
        folder_id: int,
        release_id: int,
        instance_id: int,
        target_folder_id: int,
    ) -> None:
        resp = self._request(
            "POST",
            f"/users/{username}/collection/folders/{folder_id}"
            f"/releases/{release_id}/instances/{instance_id}",
            json={"folder_id": target_folder_id},
        )
        resp.raise_for_status()
