"""031: the first external tester's cases through the real search code.

Recorded readings (`tests/fixtures/tester_round/readings.json`) are run
against recorded Discogs answers.

This file first pinned what the scan did BEFORE 031 (commit 86fe9a7): of
the tester's 15 readings it suggested the right record for 3, a wrong
record or edition for 7 — a Chinese-language LP, a country CD, "Code-20 -
Progressiv Attack", a digital release — and nothing for 5. The table below
is the corrected behavior (contracts/scan-matching.md); the old one is in
specs/031-first-tester-round/test-changes.md.
"""

from __future__ import annotations

from typing import NamedTuple

import pytest

from collection_agent.scan.search import find_candidates, find_matches
from collection_agent.settings import Settings

from tests.fixtures.tester_round import ReplayClient, load_readings

READINGS = {r.id: r for r in load_readings()}


class Expected(NamedTuple):
    suggestion: int | None  # release id of candidates[0]
    agreement: str | None  # of the suggestion
    possibilities_kind: str | None
    truth_position: int | None  # of the right record in the possibilities
    rungs: list[str]
    requests: int


CATNO_THEN_WORDS = ["catno", "catno_no_label", "artist_title"]
EVERYTHING = [
    "catno", "catno_no_label", "artist_title", "text",
    "title_label", "title", "artist",
]

AFTER_031 = {
    # the handwritten note: one letter off in the title in two runs of three
    "note-1": Expected(7903, "agrees", None, None, CATNO_THEN_WORDS, 4),
    "note-2": Expected(None, None, "looser_search", 0, EVERYTHING, 8),
    "note-3": Expected(None, None, "looser_search", 0, EVERYTHING, 8),
    # the shop sticker: one letter off in the artist
    "sticker-1": Expected(None, None, "looser_search", 0,
                          ["artist_title", "text", "title_label"], 3),
    "sticker-2": Expected(None, None, "looser_search", 0,
                          ["artist_title", "text", "title_label"], 3),
    "sticker-3": Expected(None, None, "looser_search", 0,
                          ["artist_title", "text", "title_label"], 3),
    # the back sleeve: the catalog number split into a "label" and a number
    "backsleeve-1": Expected(34014507, "agrees", None, None, CATNO_THEN_WORDS, 4),
    # ...and once with the title itself misspelled and nobody as the artist:
    # no value left to search with. The one thing left to show is a partial
    # catalog hit that is not the record — offered as a possibility, not
    # suggested
    "backsleeve-2": Expected(None, None, "looser_search", None, EVERYTHING[:-1], 7),
    "backsleeve-3": Expected(34014507, "agrees", None, None,
                             ["catno", "catno_no_label"], 2),
    # the label: a catalog number misread into another record's exact number
    "label-1": Expected(34223302, "agrees", None, None, ["catno", "text"], 3),
    "label-2": Expected(34223302, "agrees", None, None, ["catno", "text"], 3),
    "label-3": Expected(34223302, "agrees", None, None, ["catno", "text"], 3),
    # the front cover: digital releases share the catalog number
    "front-1": Expected(36334363, "agrees", None, None, ["catno"], 1),
    "front-2": Expected(36334363, "agrees", None, None,
                        ["catno", "catno_no_label"], 2),
    "front-3": Expected(36334363, "agrees", None, None, CATNO_THEN_WORDS, 4),
    # controls: what worked keeps working, with one request
    "ctl-clean-catalog": Expected(11671701, "agrees", None, None, ["catno"], 1),
    "ctl-white-label": Expected(3643262, "agrees", None, None, ["catno"], 1),
    "ctl-catalog-only": Expected(11671701, "unverified", None, None, ["catno"], 1),
    "ctl-spaced-catalog": Expected(3782602, "unverified", None, None, ["catno"], 1),
    "ctl-lead-track-with-artist": Expected(10984168, "agrees", None, None, ["catno"], 1),
    # only the release's own track list can confirm this one: one lookup
    "ctl-lead-track-no-artist": Expected(10984168, "agrees", None, None, ["catno"], 2),
}


@pytest.fixture()
def plain_settings() -> Settings:
    return Settings(_env_file=None)


def run(reading_id: str, settings: Settings):
    client = ReplayClient()
    return find_matches(client, settings, READINGS[reading_id].evidence), client


def test_every_reading_is_pinned():
    assert set(AFTER_031) == set(READINGS)


@pytest.mark.parametrize("reading_id", sorted(AFTER_031))
def test_what_the_scan_offers(reading_id, plain_settings):
    expected = AFTER_031[reading_id]
    reading = READINGS[reading_id]
    match, client = run(reading_id, plain_settings)

    suggestion = match.candidates[0] if match.candidates else None
    assert (suggestion.release_id if suggestion else None) == expected.suggestion
    assert (suggestion.agreement if suggestion else None) == expected.agreement
    assert match.possibilities_kind == expected.possibilities_kind
    offered = [c.release_id for c in match.possibilities]
    position = next((i for i, rid in enumerate(offered) if rid in reading.truth), None)
    assert position == expected.truth_position
    assert match.rungs_tried == expected.rungs
    assert len(client.requests) == expected.requests


@pytest.mark.parametrize("reading_id", sorted(AFTER_031))
def test_invariants(reading_id, plain_settings):
    """contracts/scan-matching.md §10."""
    reading = READINGS[reading_id]
    match, client = run(reading_id, plain_settings)
    # 2: a suggestion and a list of possibilities never come together
    assert not (match.candidates and match.possibilities)
    # 6: the budget holds, and the trace counts what was spent
    assert len(client.requests) <= plain_settings.scan_search_budget
    assert match.trace["requests"] == len(client.requests)
    # SC-003: what is suggested is the record in the frame, or nothing is
    if match.candidates:
        assert match.candidates[0].release_id in reading.truth
    assert match.trace["from"] == (
        "candidates" if match.candidates
        else "possibilities" if match.possibilities else "none"
    )


def test_the_tally(plain_settings):
    """SC-004a, the recorded half: no wrong suggestion; the right record
    suggested or listed in at least 12 of the tester's 15 readings."""
    suggested = listed = not_offered = wrong = 0
    for reading in load_readings(controls=False):
        match = find_matches(ReplayClient(), plain_settings, reading.evidence)
        if match.candidates:
            if match.candidates[0].release_id in reading.truth:
                suggested += 1
            else:
                wrong += 1
        elif any(c.release_id in reading.truth for c in match.possibilities):
            listed += 1
        else:
            not_offered += 1
    assert (suggested, listed, not_offered, wrong) == (9, 5, 1, 0)


def test_the_journal_trace_explains_a_wrong_catalog_number(plain_settings):
    """FR-014: why "Code-20" is no longer suggested is readable afterwards."""
    match, _ = run("label-1", plain_settings)
    assert match.trace["rungs"][0] == {
        "rung": "catno", "results": 18, "discarded": {"title": 18},
    }
    assert match.trace["rungs"][1]["rung"] == "text"
    assert match.trace["rungs"][1]["kept"] == 4


def test_digital_releases_come_after_the_vinyl(plain_settings):
    """SC-004: all four share the catalog number; the vinyl is suggested."""
    match, _ = run("front-1", plain_settings)
    assert [c.digital_only for c in match.candidates] == [False, True, True, True]


def test_a_budget_of_one_returns_what_the_first_search_left(plain_settings):
    tight = plain_settings.model_copy(update={"scan_search_budget": 1})
    client = ReplayClient()
    match = find_matches(client, tight, READINGS["label-1"].evidence)
    assert len(client.requests) == 1
    assert match.candidates == [] and match.possibilities == []
    assert match.rungs_tried == ["catno"]

    client = ReplayClient()
    match = find_matches(client, tight, READINGS["ctl-clean-catalog"].evidence)
    assert match.candidates[0].release_id == 11671701


def test_the_eval_entry_point_returns_what_a_person_could_pick(plain_settings):
    """`find_candidates` (the eval's seam) = the suggestion-grade list, or
    the possibilities when there is none."""
    candidates, _more, tried = find_candidates(
        ReplayClient(), plain_settings, READINGS["sticker-1"].evidence
    )
    assert [c.release_id for c in candidates] == [33811686]
    assert tried == ["artist_title", "text", "title_label"]
    candidates, _more, _ = find_candidates(
        ReplayClient(), plain_settings, READINGS["front-1"].evidence
    )
    assert candidates[0].release_id == 36334363
