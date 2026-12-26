"""031: the first external tester's cases as recorded text.

`readings.json` holds what the photo reading returned; `discogs.json`
holds what Discogs answered to every request the scan makes for them
(captured by `scripts/capture_tester_round.py`). Tests replay both
through the real matching code — no image, no live call.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from collection_agent.scan.models import ScanEvidence

HERE = Path(__file__).resolve().parent
READINGS_PATH = HERE / "readings.json"
DISCOGS_PATH = HERE / "discogs.json"

#: fields of a search result the scan consumes — nothing else is recorded
RESULT_FIELDS = (
    "id", "title", "year", "country", "format", "label", "catno", "thumb",
    "uri", "master_id",
)
THUMB_PLACEHOLDER = "https://example.invalid/thumb.jpg"


@dataclass(frozen=True)
class Reading:
    id: str
    evidence: ScanEvidence
    truth: tuple[int, ...]
    control: bool = False


def load_readings(*, controls: bool | None = None) -> list[Reading]:
    """The tester's readings, the controls, or both (controls=None)."""
    raw = json.loads(READINGS_PATH.read_text(encoding="utf-8"))
    out: list[Reading] = []
    if controls in (None, False):
        out += [_reading(r, False) for r in raw["readings"]]
    if controls in (None, True):
        out += [_reading(r, True) for r in raw["controls"]]
    return out


def _reading(raw: dict[str, Any], control: bool) -> Reading:
    return Reading(
        id=raw["id"],
        evidence=ScanEvidence(**raw["evidence"]),
        truth=tuple(raw["truth"]),
        control=control,
    )


def request_key(endpoint: str, params: dict[str, Any] | None = None) -> str:
    """One readable key per distinct request."""
    clean = {
        k: v for k, v in sorted((params or {}).items()) if k not in ("page", "type")
    }
    return endpoint + " " + json.dumps(clean, ensure_ascii=False, sort_keys=True)


def trim_search(payload: dict[str, Any]) -> dict[str, Any]:
    results = []
    for item in payload.get("results") or []:
        kept = {k: item[k] for k in RESULT_FIELDS if k in item}
        if kept.get("thumb"):
            kept["thumb"] = THUMB_PLACEHOLDER
        results.append(kept)
    items = payload.get("pagination", {}).get("items", len(results))
    return {"pagination": {"items": items}, "results": results}


def trim_release(payload: dict[str, Any] | None) -> dict[str, Any] | None:
    if payload is None:
        return None
    return {
        "id": payload.get("id"),
        "title": payload.get("title"),
        "tracklist": [
            {"title": t.get("title", "")} for t in payload.get("tracklist") or []
        ],
    }


class UnrecordedRequest(AssertionError):
    """The code under test asked Discogs something the fixtures do not hold."""


class ReplayClient:
    """Answers from `discogs.json`; counts requests; an unrecorded request
    fails the test instead of returning an empty page."""

    def __init__(self, store: dict[str, Any] | None = None):
        self._store = (
            store
            if store is not None
            else json.loads(DISCOGS_PATH.read_text(encoding="utf-8"))
        )
        self.requests: list[str] = []

    def _answer(self, key: str) -> Any:
        self.requests.append(key)
        if key not in self._store:
            raise UnrecordedRequest(
                f"not recorded: {key}\n"
                "re-run scripts/capture_tester_round.py with a Discogs token"
            )
        return json.loads(json.dumps(self._store[key]))  # a fresh copy

    def search_releases(self, params: dict[str, Any]) -> dict[str, Any]:
        return self._answer(request_key("search", params))

    def get_release(self, release_id: int) -> dict[str, Any] | None:
        return self._answer(request_key(f"release/{release_id}"))


class RecordingClient:
    """Wraps a live client and records, trimmed, every answer it gives."""

    def __init__(self, live, store: dict[str, Any]):
        self._live = live
        self.store = store

    def search_releases(self, params: dict[str, Any]) -> dict[str, Any]:
        key = request_key("search", params)
        if key not in self.store:
            self.store[key] = trim_search(self._live.search_releases(params))
        return json.loads(json.dumps(self.store[key]))

    def get_release(self, release_id: int) -> dict[str, Any] | None:
        key = request_key(f"release/{release_id}")
        if key not in self.store:
            self.store[key] = trim_release(self._live.get_release(release_id))
        return json.loads(json.dumps(self.store[key]))
