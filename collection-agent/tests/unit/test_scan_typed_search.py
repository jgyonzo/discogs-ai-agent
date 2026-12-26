"""031 (FR-021d, tester case S9): a typed name with one word the keyboard
"corrected". Discogs' free-text search needs every word to match."""

from __future__ import annotations

import pytest

from collection_agent.scan import matching
from collection_agent.scan.search import fewer_words, find_matches_text

from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.fake_client import FakeDiscogsClient

TYPED = "Those Norwegians Da Kingdom D'mazda"  # "Kingue" was "corrected"
RIGHT = payloads.search_result(7903, title="Those Norwegians - Da Kingue D'mazda")
OTHER = payloads.search_result(1, title="Those Norwegians - Kaminzky Park")


def answering(table):
    """A fake whose free-text search answers by the exact text asked."""
    client = FakeDiscogsClient(instances=[], details={})
    client.search_handler = lambda params: payloads.search_page(
        table.get(params.get("q"), [])
    )
    client.asked = lambda: [p["q"] for p in client.searches]
    return client


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ("a b c d", ["a b c", "b c d", "a b", "c d"]),
        ("a b c", ["a b", "b c"]),
        ("a b", ["a", "b"]),
        ("a", []),
        ("", []),
        ("  a   b  ", ["a", "b"]),
    ],
)
def test_words_are_left_out_from_either_end_tightest_first(typed, expected):
    assert fewer_words(typed) == expected


def test_a_name_that_finds_results_is_searched_once_as_before(settings):
    client = answering({TYPED: [RIGHT]})
    match = find_matches_text(client, settings, TYPED)
    assert [c.release_id for c in match.candidates] == [7903]
    assert match.possibilities == [] and match.possibilities_kind is None
    assert client.asked() == [TYPED]
    assert client.searches[0]["per_page"] == settings.scan_candidates_max
    assert match.trace == {
        "requests": 1, "rungs": [{"rung": "text", "results": 1}], "from": "candidates",
    }


def test_one_wrong_word_in_the_middle_still_finds_the_record(settings):
    client = answering({"Those Norwegians": [OTHER, RIGHT]})
    match = find_matches_text(client, settings, TYPED)
    assert match.candidates == []
    # closest to what was typed first, not Discogs' order
    assert [c.release_id for c in match.possibilities] == [7903, 1]
    assert match.possibilities_kind == "looser_search"
    assert client.asked() == [
        TYPED,
        "Those Norwegians Da Kingdom",
        "Norwegians Da Kingdom D'mazda",
        "Those Norwegians Da",
        "Da Kingdom D'mazda",
        "Those Norwegians",
    ]
    assert match.rungs_tried == ["text", "fewer_words"]
    assert match.trace["from"] == "possibilities"
    assert match.trace["rungs"][-1] == {
        "rung": "fewer_words", "q": "Those Norwegians", "results": 2,
    }


def test_a_wrong_first_word_is_found_from_the_other_end(settings):
    client = answering({"Norwegians Da Kingue D'mazda": [RIGHT]})
    match = find_matches_text(client, settings, "Thise Norwegians Da Kingue D'mazda")
    assert [c.release_id for c in match.possibilities] == [7903]
    assert len(client.searches) == 3


def test_the_first_search_that_finds_anything_stops_the_rest(settings):
    client = answering({
        "Those Norwegians Da Kingdom": [RIGHT], "Those Norwegians": [OTHER],
    })
    find_matches_text(client, settings, TYPED)
    assert client.asked() == [TYPED, "Those Norwegians Da Kingdom"]


def test_looser_searches_look_deeper_so_the_order_is_decided_before_the_cap(settings):
    many = [
        payloads.search_result(100 + i, title=f"Those Norwegians - Record {i}")
        for i in range(20)
    ] + [RIGHT]
    client = answering({"Those Norwegians": many})
    match = find_matches_text(client, settings, TYPED)
    assert client.searches[-1]["per_page"] == max(
        settings.scan_catno_search_depth, settings.scan_candidates_max
    )
    assert match.possibilities[0].release_id == 7903  # was 21st of 21
    assert len(match.possibilities) == settings.scan_candidates_max
    assert match.more_matches is True


def test_the_scan_budget_bounds_the_retries(settings):
    tight = settings.model_copy(update={"scan_search_budget": 3})
    client = answering({})
    match = find_matches_text(client, tight, "a b c d e f g h")
    assert len(client.searches) == 3
    assert match.trace == {
        "requests": 3,
        "rungs": [
            {"rung": "text", "results": 0},
            {"rung": "fewer_words", "q": "a b c d e f g", "results": 0},
            {"rung": "fewer_words", "q": "b c d e f g h", "results": 0},
        ],
        "from": "none",
    }
    assert match.candidates == [] and match.possibilities == []


def test_one_word_that_finds_nothing_is_not_retried(settings):
    client = answering({})
    find_matches_text(client, settings, "Alcachofa")
    assert client.asked() == ["Alcachofa"]


def test_possibilities_are_verbatim_and_never_marked_as_agreeing(settings):
    client = answering({"Those Norwegians": [RIGHT]})
    (possibility,) = find_matches_text(client, settings, TYPED).possibilities
    assert possibility.title == RIGHT["title"]
    assert possibility.agreement == "unverified"


def test_closeness_counts_the_typed_words_found(settings):
    closer = matching.similarity_to_text(TYPED, RIGHT)
    further = matching.similarity_to_text(TYPED, OTHER)
    assert closer > further > 0
    assert matching.similarity_to_text(TYPED, {"title": ""}) == 0.0
    assert matching.similarity_to_text("", RIGHT) == 0.0
