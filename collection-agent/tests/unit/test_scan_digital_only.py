"""031 (US3, FR-015/016): which releases exist only as files — said on
every candidate, wherever it was built."""

from __future__ import annotations

import pytest

from collection_agent.scan.models import ScanEvidence
from collection_agent.scan.search import (
    candidates_from_versions,
    find_candidates_text,
    find_matches,
    find_matches_text,
    pending_duplicate_checker,
)

from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.fake_client import FakeDiscogsClient

VINYL = ["Vinyl", '12"', "33 ⅓ RPM"]
FILES = ["File", "MP3", "320 kbps"]
BOTH = ["Vinyl", "File"]


def client_with(results, key="catno"):
    client = FakeDiscogsClient(instances=[], details={})
    client.search_responses[key] = payloads.search_page(results)
    return client


def result(release_id, formats, **kw):
    return payloads.search_result(
        release_id, title="Marc Houle - Breakout", formats=formats, catno="MEANT 030", **kw
    )


EVIDENCE = ScanEvidence(artist="Marc Houle", title="Breakout", catno="MEANT 030")


def test_the_vinyl_comes_before_the_files_that_matched_first(settings):
    """Tester case S3: the catalog number matches three digital releases
    and the vinyl; Discogs lists the digital ones first."""
    client = client_with([result(1, FILES), result(2, FILES), result(3, VINYL)])
    match = find_matches(client, settings, EVIDENCE)
    assert [(c.release_id, c.digital_only) for c in match.candidates] == [
        (3, False), (1, True), (2, True),
    ]


def test_when_only_files_exist_they_are_still_offered_and_flagged(settings):
    client = client_with([result(1, FILES), result(2, FILES)])
    match = find_matches(client, settings, EVIDENCE)
    assert [(c.release_id, c.digital_only) for c in match.candidates] == [
        (1, True), (2, True),
    ]


def test_a_better_match_still_wins_over_the_carrier(settings):
    """Physical-first breaks ties; it never promotes a worse match."""
    client = client_with([
        payloads.search_result(1, title="Marc Houle - Breakout", formats=FILES,
                               catno="MEANT 030"),
        payloads.search_result(2, title="Someone - Unrelated Words", formats=VINYL,
                               catno="MEANT 0301"),
    ])
    match = find_matches(client, settings, EVIDENCE)
    assert match.candidates[0].release_id == 1


@pytest.mark.parametrize(
    ("formats", "digital"),
    [(VINYL, False), (FILES, True), (BOTH, False), ([], False), (None, False),
     (["CD", "Album"], False), (["File"], True), (["Hybrid", "DualDisc"], False)],
)
def test_the_flag_on_search_results(settings, formats, digital):
    item = result(1, formats)
    if formats is None:
        item.pop("format", None)
    (candidate,) = find_matches(client_with([item]), settings, EVIDENCE).candidates
    assert candidate.digital_only is digital


def test_the_flag_on_typed_searches(settings):
    client = client_with([result(1, FILES), result(2, VINYL)], key="q")
    candidates, _ = find_candidates_text(client, settings, "marc houle breakout")
    assert [(c.release_id, c.digital_only) for c in candidates] == [(1, True), (2, False)]
    match = find_matches_text(client, settings, "marc houle breakout")
    assert [c.digital_only for c in match.candidates] == [True, False]


def test_the_flag_on_possibilities(settings):
    client = FakeDiscogsClient(instances=[], details={})
    client.search_handler = lambda params: payloads.search_page(
        [result(1, FILES)] if set(params) - {"per_page", "page"} == {"artist"} else []
    )
    match = find_matches(
        client, settings, ScanEvidence(artist="Marc Houle", title="Brakeout")
    )
    assert [(c.release_id, c.digital_only) for c in match.possibilities] == [(1, True)]


def test_the_flag_on_the_other_editions_of_a_master(settings):
    """A master version carries ONE comma-joined format string."""
    payload = payloads.versions_page([
        payloads.version_item(11, fmt="File, MP3, 320 kbps"),
        payloads.version_item(12, fmt='Vinyl, 12", 33 ⅓ RPM'),
        payloads.version_item(13, fmt="File, FLAC, Vinyl"),
    ])
    candidates, _ = candidates_from_versions(
        payload, 5001, settings, pending_duplicate_checker, exclude_ids=set()
    )
    assert [(c.release_id, c.digital_only) for c in candidates] == [
        (11, True), (12, False), (13, False),
    ]
    # the format string stays as Discogs sent it
    assert candidates[0].formats == ["File, MP3, 320 kbps"]
