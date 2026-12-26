"""031 T026: the ladder (contracts/scan-matching.md §3, §6–§9) with
scripted Discogs answers."""

from __future__ import annotations

import pytest

from collection_agent.discogs.client import DiscogsServerError
from collection_agent.scan.models import ScanEvidence
from collection_agent.scan.search import compose_query, find_matches

from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.fake_client import FakeDiscogsClient

RIGHT = "Marc Houle - Breakout"
WRONG = "Code-20 - Progressiv Attack"


def hit(release_id, title=RIGHT, **kw):
    return payloads.search_result(release_id, title=title, **kw)


def scripted(**by_shape):
    """A fake whose searches are told apart by their parameters:
    barcode | catno_label | catno | artist_title | q | title_label | title
    | artist."""
    client = FakeDiscogsClient(instances=[], details={})

    def shape(params):
        if "barcode" in params:
            return "barcode"
        if "catno" in params:
            return "catno_label" if "label" in params else "catno"
        if "q" in params:
            return "q"
        if "artist" in params and "release_title" in params:
            return "artist_title"
        if "release_title" in params:
            return "title_label" if "label" in params else "title"
        return "artist"

    def handler(params):
        results = by_shape.get(shape(params), [])
        return payloads.search_page(results)

    client.search_handler = handler
    client.shapes = lambda: [shape(p) for p in client.searches]
    return client


def ids(candidates):
    return [c.release_id for c in candidates]


FULL = ScanEvidence(artist="Marc Houle", title="Breakout", label="Items & Things",
                    catno="MEANT 030")


# --- a result that contradicts the reading is not the answer (US2) ------------


def test_a_catalog_search_whose_results_all_contradict_counts_as_empty(settings):
    client = scripted(
        catno_label=[hit(1, WRONG, catno="MEANT 030")],
        catno=[hit(1, WRONG, catno="MEANT 030")],
        artist_title=[hit(2)],
    )
    match = find_matches(client, settings, FULL)
    assert ids(match.candidates) == [2]
    assert match.candidates[0].agreement == "agrees"
    assert match.rungs_tried == ["catno", "catno_no_label", "artist_title"]
    assert match.trace["rungs"][0] == {
        "rung": "catno", "results": 1, "discarded": {"title": 1},
    }


def test_what_fits_comes_first_and_what_contradicts_is_dropped(settings):
    client = scripted(
        catno_label=[hit(1, WRONG, catno="MEANT 030"), hit(2, catno="MEANT 030")]
    )
    match = find_matches(client, settings, FULL)
    assert ids(match.candidates) == [2]
    assert client.shapes() == ["catno_label"]  # one request, as before 031


def test_a_barcode_match_is_never_discarded(settings):
    ev = ScanEvidence(title="Breakout", barcode="0123456789012")
    client = scripted(barcode=[hit(1, WRONG)])
    match = find_matches(client, settings, ev)
    assert ids(match.candidates) == [1]
    assert match.candidates[0].agreement == "agrees"


def test_nothing_comparable_was_read_the_result_is_kept_unverified(settings):
    client = scripted(catno=[hit(1, WRONG, catno="X-1")])
    match = find_matches(client, settings, ScanEvidence(catno="X-1"))
    assert ids(match.candidates) == [1]
    assert match.candidates[0].agreement == "unverified"


def test_an_agreeing_artist_keeps_a_result_whose_title_differs(settings):
    """On a 12" the "title" read is often a track of the record."""
    ev = ScanEvidence(artist="Marc Houle", title="Bay Of Figs", catno="MEANT 030")
    client = scripted(catno=[hit(1, "Marc Houle - Restore", catno="MEANT 030")])
    match = find_matches(client, settings, ev)
    assert ids(match.candidates) == [1]
    assert client.release_fetches == []  # no lookup needed


# --- the label (FR-021f) ---------------------------------------------------------


def test_the_catalog_search_is_retried_without_the_label(settings):
    client = scripted(catno=[hit(2, catno="MEANT 030")])
    match = find_matches(client, settings, FULL)
    assert ids(match.candidates) == [2]
    assert client.shapes() == ["catno_label", "catno"]
    assert client.searches[0]["label"] == "Items & Things"
    assert "label" not in client.searches[1]


def test_no_retry_when_no_label_was_read(settings):
    client = scripted()
    find_matches(client, settings, ScanEvidence(catno="MEANT 030"))
    assert client.shapes() == ["catno"]


# --- the track list (§3) -----------------------------------------------------------


LEAD_TRACK = ScanEvidence(title="Bay Of Figs", catno="MEANT 030",
                          tracks=["Bay Of Figs", "Borrowed Gear"])


def with_tracklists(client, **tracklists):
    client._details.update({
        int(rid): {"id": int(rid), "tracklist": [{"title": t} for t in titles]}
        for rid, titles in tracklists.items()
    })
    return client


def test_an_exact_catalog_match_is_checked_against_its_track_list(settings):
    client = with_tracklists(
        scripted(catno=[hit(1, "Marc Houle - Restore", catno="MEANT 030")]),
        **{"1": ["Bay Of Figs", "Borrowed Gear"]},
    )
    match = find_matches(client, settings, LEAD_TRACK)
    assert ids(match.candidates) == [1]
    assert match.candidates[0].agreement == "agrees"
    assert client.release_fetches == [1]
    assert match.trace["requests"] == 2


def test_a_track_list_that_does_not_fit_confirms_the_contradiction(settings):
    client = with_tracklists(
        scripted(catno=[hit(1, WRONG, catno="MEANT 030")]),
        **{"1": ["Progressiv Attack", "Acid Rain"]},
    )
    match = find_matches(client, settings, LEAD_TRACK)
    assert match.candidates == []
    assert client.release_fetches == [1]


def test_only_exact_catalog_matches_are_looked_up(settings):
    client = scripted(catno=[hit(1, WRONG, catno="MEANT 0301")])
    find_matches(client, settings, LEAD_TRACK)
    assert client.release_fetches == []


def test_no_lookup_when_something_already_fits(settings):
    client = scripted(
        catno=[hit(1, "Marc Houle - Bay Of Figs", catno="MEANT 030"),
               hit(2, WRONG, catno="MEANT 030")]
    )
    match = find_matches(client, settings, LEAD_TRACK)
    assert ids(match.candidates) == [1]
    assert client.release_fetches == []


def test_the_number_of_lookups_is_capped_and_pressings_share_a_verdict(settings):
    client = with_tracklists(
        scripted(catno=[
            hit(1, "Marc Houle - Restore", catno="MEANT 030", master_id=77),
            hit(2, "Marc Houle - Restore", catno="MEANT 030", master_id=77),
            hit(3, WRONG, catno="MEANT 030"),
        ]),
        **{"1": ["Bay Of Figs"], "3": ["Bay Of Figs"]},
    )
    match = find_matches(client, settings, LEAD_TRACK)
    # one lookup (the default cap): its verdict covers the other pressing
    # of the same master; the third result is not looked up
    assert client.release_fetches == [1]
    assert ids(match.candidates) == [1, 2]


def test_lookups_can_be_turned_off(settings):
    off = settings.model_copy(update={"scan_tracklist_checks_max": 0})
    client = with_tracklists(
        scripted(catno=[hit(1, "Marc Houle - Restore", catno="MEANT 030")]),
        **{"1": ["Bay Of Figs"]},
    )
    match = find_matches(client, off, LEAD_TRACK)
    assert client.release_fetches == []
    assert match.candidates == []


def test_a_failed_lookup_is_no_rescue_and_no_scan_failure(settings):
    client = scripted(catno=[hit(1, WRONG, catno="MEANT 030")])
    client._release_failures[1] = DiscogsServerError("Discogs 5xx after retries")
    match = find_matches(client, settings, LEAD_TRACK)
    assert match.candidates == []
    assert match.trace["requests"] >= 2  # the attempt counts against the budget


# --- searches built from the words read (§6) --------------------------------------


def test_results_of_the_words_read_are_never_dropped_only_put_behind(settings):
    ev = ScanEvidence(artist="Marc Houle", title="Breakout")
    client = scripted(artist_title=[hit(1, WRONG), hit(2), hit(3, WRONG)])
    match = find_matches(client, settings, ev)
    assert ids(match.candidates) == [2, 1, 3]
    assert [c.agreement for c in match.candidates] == [
        "agrees", "unverified", "unverified",
    ]
    assert match.trace["rungs"][0] == {
        "rung": "artist_title", "results": 3, "kept": 1, "unconfirmed": {"title": 2},
    }


def test_when_none_of_them_fits_they_are_possibilities_not_a_suggestion(settings):
    ev = ScanEvidence(title="Breakout", tracks=["Bay Of Figs"])
    client = scripted(q=[hit(1, WRONG), hit(2, "Someone - Else")])
    match = find_matches(client, settings, ev)
    assert match.candidates == []
    assert ids(match.possibilities) == [1, 2]  # Discogs' own order
    assert match.possibilities_kind == "looser_search"
    assert match.trace["from"] == "possibilities"
    # Discogs did find something for those words: no looser search is spent
    assert client.shapes() == ["q"]


def test_various_artists_is_sent_as_various_and_left_out_of_free_text(settings):
    ev = ScanEvidence(artist="Various Artists", title="Detroit On The Move Vol. 2",
                      label="UAR")
    client = scripted()
    find_matches(client, settings, ev)
    assert client.searches[0]["artist"] == "Various"
    assert compose_query(ev) == "Detroit On The Move Vol. 2 UAR"
    assert "artist" not in client.shapes()  # nobody to search by


# --- looser searches (§7) -----------------------------------------------------------


NEAR_MISS = ScanEvidence(artist="Pavel Iuding", title="Days Gone By",
                         label="Quality Vibe Records")


def test_looser_searches_run_in_order_and_stop_at_the_first_that_finds(settings):
    client = scripted(title=[hit(5, "Someone Else - Days Gone By"),
                             hit(6, "Pavel Iudin - Days Gone By")])
    match = find_matches(client, settings, NEAR_MISS)
    assert client.shapes() == ["artist_title", "q", "title_label", "title"]
    assert match.candidates == []
    # ordered by closeness to what was read, not by Discogs
    assert ids(match.possibilities) == [6, 5]
    assert match.possibilities_kind == "looser_search"
    assert all(c.agreement == "unverified" for c in match.possibilities)


def test_looser_searches_send_fewer_values(settings):
    client = scripted()
    match = find_matches(client, settings, NEAR_MISS)
    by_shape = dict(zip(client.shapes(), client.searches))
    assert {k: v for k, v in by_shape["title_label"].items() if k not in ("per_page", "page")} == {
        "release_title": "Days Gone By", "label": "Quality Vibe Records",
    }
    assert set(by_shape["title"]) - {"per_page", "page"} == {"release_title"}
    assert set(by_shape["artist"]) - {"per_page", "page"} == {"artist"}
    assert match.trace["from"] == "none"
    assert match.candidates == [] and match.possibilities == []


def test_possibilities_are_capped(settings):
    client = scripted(artist=[hit(100 + i, f"Pavel Iudin - Record {i}") for i in range(20)])
    match = find_matches(client, settings, NEAR_MISS)
    assert len(match.possibilities) == settings.scan_candidates_max
    assert match.more_matches is True


# --- only a label was read (§8, FR-010) --------------------------------------------


def test_a_label_alone_gives_a_list_never_a_suggestion(settings):
    client = scripted(q=[hit(1, "A - One"), hit(2, "B - Two")])
    match = find_matches(client, settings, ScanEvidence(label="Crosstown Rebels"))
    assert match.candidates == []
    assert ids(match.possibilities) == [1, 2]
    assert match.possibilities_kind == "label_only"
    assert client.searches[0]["q"] == "Crosstown Rebels"
    assert match.rungs_tried == ["text"]


# --- partial catalog hits (024 preserved) -------------------------------------------


def test_partial_catalog_hits_stay_behind_the_exact_ones(settings):
    client = scripted(catno=[hit(1, catno="SUB 150"), hit(2, catno="SUB 15"),
                             hit(3, catno="SUB 152")])
    match = find_matches(client, settings, ScanEvidence(catno="SUB 15"))
    assert ids(match.candidates) == [2, 1, 3]


def test_partial_catalog_hits_alone_are_possibilities_the_last_resort(settings):
    ev = ScanEvidence(artist="Marc Houle", title="Breakout", catno="030")
    client = scripted(catno=[hit(1, "Someone - Brake Out Of It", catno="X 0301")])
    match = find_matches(client, settings, ev)
    assert match.candidates == []
    assert ids(match.possibilities) == [1]
    # the words read and the looser searches were tried first
    assert client.shapes() == ["catno", "artist_title", "q", "title", "artist"]


# --- budget (§9) ----------------------------------------------------------------------


@pytest.mark.parametrize("budget", [1, 2, 3, 5])
def test_the_budget_is_never_exceeded(settings, budget):
    tight = settings.model_copy(update={"scan_search_budget": budget})
    client = scripted(catno_label=[hit(1, WRONG, catno="MEANT 030")])
    match = find_matches(client, tight, FULL)
    assert len(client.searches) + len(client.release_fetches) <= budget
    assert match.trace["requests"] <= budget
    assert len(match.rungs_tried) <= budget


# --- what is computed never replaces what is copied (019/022) -----------------------


def test_candidates_stay_verbatim_next_to_the_computed_fields(settings):
    item = payloads.search_result(
        9, title="Marc Houle - Breakout 12”", year="2023", country="Germany",
        formats=["File", "MP3"], labels=["Items & Things"], catno="MEANT 030",
        thumb="https://i.discogs.com/t.jpg", uri="/release/9-x", master_id=4,
    )
    client = scripted(catno_label=[item])
    candidate = find_matches(client, settings, FULL).candidates[0]
    assert candidate.title == item["title"]
    assert candidate.formats == item["format"]
    assert candidate.labels == item["label"]
    assert candidate.catno == item["catno"]
    assert candidate.thumb_url == item["thumb"]
    assert candidate.discogs_uri == item["uri"]
    assert (candidate.agreement, candidate.digital_only) == ("agrees", True)
