"""031: the first external tester's cases through the real search code.

Recorded readings (`tests/fixtures/tester_round/readings.json`) are run
against recorded Discogs answers. This file first pinned what the scan did
BEFORE 031 — six confident wrong suggestions among them — and is updated,
on purpose, by each commit that corrects a case
(specs/031-first-tester-round/test-changes.md).
"""

from __future__ import annotations

import pytest

from collection_agent.scan.search import find_candidates
from collection_agent.settings import Settings

from tests.fixtures.tester_round import ReplayClient, load_readings

READINGS = {r.id: r for r in load_readings()}

# reading id -> (first candidate's release id, rungs tried, Discogs requests)
BEFORE_031 = {
    "note-1": (7903, ["catno", "artist_title"], 2),
    "note-2": (None, ["catno", "artist_title", "text"], 3),
    "note-3": (None, ["catno", "artist_title", "text"], 3),
    "sticker-1": (None, ["artist_title", "text"], 2),
    "sticker-2": (None, ["artist_title", "text"], 2),
    "sticker-3": (None, ["artist_title", "text"], 2),
    # a Chinese-language LP whose catalog number contains "020"
    "backsleeve-1": (36804439, ["catno"], 1),
    "backsleeve-2": (36804439, ["catno"], 1),
    # the country CD the tester was shown ("UARCD 1020")
    "backsleeve-3": (34404091, ["catno"], 1),
    # "Code-20 - Progressiv Attack": an exact match on a misread catalog number
    "label-1": (147130, ["catno"], 1),
    "label-2": (147130, ["catno"], 1),
    "label-3": (147130, ["catno"], 1),
    # a digital release ahead of the vinyl
    "front-1": (34910597, ["catno"], 1),
    "front-2": (36334363, ["catno", "artist_title"], 2),
    "front-3": (36334363, ["catno", "artist_title"], 2),
    "ctl-clean-catalog": (11671701, ["catno"], 1),
    "ctl-white-label": (3643262, ["catno"], 1),
    "ctl-catalog-only": (11671701, ["catno"], 1),
    "ctl-spaced-catalog": (3782602, ["catno"], 1),
    "ctl-lead-track-with-artist": (10984168, ["catno"], 1),
    "ctl-lead-track-no-artist": (10984168, ["catno"], 1),
}


@pytest.fixture()
def plain_settings() -> Settings:
    return Settings(_env_file=None)


def test_every_reading_is_pinned():
    assert set(BEFORE_031) == set(READINGS)


@pytest.mark.parametrize("reading_id", sorted(BEFORE_031))
def test_what_the_scan_suggests(reading_id, plain_settings):
    first, rungs, requests = BEFORE_031[reading_id]
    client = ReplayClient()
    candidates, _more, tried = find_candidates(
        client, plain_settings, READINGS[reading_id].evidence
    )
    assert (candidates[0].release_id if candidates else None) == first
    assert tried == rungs
    assert len(client.requests) == requests


def test_the_tally_before_031(plain_settings):
    """Of the tester's 15 readings: 6 wrong records and 1 wrong edition
    suggested, nothing for 5, the right record for 3."""
    right = wrong = nothing = 0
    for reading in load_readings(controls=False):
        candidates, _, _ = find_candidates(
            ReplayClient(), plain_settings, reading.evidence
        )
        if not candidates:
            nothing += 1
        elif candidates[0].release_id in reading.truth:
            right += 1
        else:
            wrong += 1
    assert (right, wrong, nothing) == (3, 7, 5)
