"""031 (US4b backend, FR-014): possibilities on the wire and in the
journal — offered next to an empty suggestion list, addable under the same
gates as a suggestion, and every outcome explained by its search trace."""

from __future__ import annotations

import json

from collection_agent.scan.server import NO_RESULTS_MESSAGE

from tests.fixtures import discogs_payloads as payloads
from tests.fixtures.sectioned import make_sectioned
from tests.fixtures.sectioned import post_photo as post_photo_at
from tests.integration.test_scan_server import make_client, post_photo

# the tester's shop sticker: the artist one letter off
NEAR_MISS = json.dumps({
    "artist": "Pavel Iuding", "title": "Days Gone By", "label": "Quality Vibe Records",
})
RIGHT = payloads.search_result(33811686, title="Pavel Iudin - Days Gone By")


def looser_only(discogs, *results):
    """Exact searches find nothing; the search by title and label finds
    `results`."""
    def handler(params):
        if "release_title" in params and "label" in params and "artist" not in params:
            return payloads.search_page(list(results))
        return payloads.search_page([])
    discogs.search_handler = handler


def journal(session):
    path = session.journal.path
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_possibilities_come_next_to_an_empty_suggestion_list(settings, store):
    client, discogs, session = make_client(settings, store, vision_script=[NEAR_MISS])
    looser_only(discogs, RIGHT)
    body = post_photo(client).json()

    assert body["candidates"] == []
    assert [c["release_id"] for c in body["possibilities"]] == [33811686]
    assert body["possibilities_kind"] == "looser_search"
    assert body["possibilities"][0]["agreement"] == "unverified"
    # a client that does not know the new field sees today's "no results"
    assert body["message"] == NO_RESULTS_MESSAGE
    # the scan stays open: nothing is journaled until the person acts
    assert journal(session) == []


def test_a_possibility_is_added_through_the_same_gate_as_a_suggestion(settings, store):
    client, discogs, session = make_client(settings, store, vision_script=[NEAR_MISS])
    looser_only(discogs, RIGHT)
    body = post_photo(client).json()

    refused = client.post("/api/add", json={"scan_id": body["scan_id"], "release_id": 999})
    assert refused.status_code == 403
    assert discogs.adds == []

    added = client.post(
        "/api/add", json={"scan_id": body["scan_id"], "release_id": 33811686}
    )
    assert added.json()["status"] == "added"
    assert [rid for _, _, rid in discogs.adds] == [33811686]
    (line,) = journal(session)
    assert line["outcome"] == "added" and line["release_id"] == 33811686
    assert line["evidence_kinds"] == ["artist_title", "text", "title_label"]
    assert line["search"] == {
        "requests": 3,
        "rungs": [
            {"rung": "artist_title", "results": 0},
            {"rung": "text", "results": 0},
            {"rung": "title_label", "results": 1},
        ],
        "from": "possibilities",
    }


def test_abandoned_possibilities_are_closed_by_the_next_scan(settings, store):
    client, discogs, session = make_client(
        settings, store, vision_script=[NEAR_MISS, NEAR_MISS]
    )
    looser_only(discogs, RIGHT)
    first = post_photo(client).json()["scan_id"]
    post_photo(client)
    (line,) = journal(session)
    assert (line["scan_id"], line["outcome"]) == (first, "skipped")
    assert line["detail"] == "auto-closed: superseded by a new scan"
    assert line["search"]["from"] == "possibilities"


def test_nothing_at_all_is_journaled_with_what_was_tried(settings, store):
    client, discogs, session = make_client(settings, store, vision_script=[NEAR_MISS])
    body = post_photo(client).json()
    assert body["candidates"] == [] and body["possibilities"] == []
    assert body["possibilities_kind"] is None
    assert body["message"] == NO_RESULTS_MESSAGE
    (line,) = journal(session)
    assert line["outcome"] == "no_match"
    assert line["search"]["from"] == "none"
    assert [r["rung"] for r in line["search"]["rungs"]] == [
        "artist_title", "text", "title_label", "title", "artist",
    ]


def test_a_dropped_wrong_record_is_explained_in_the_journal(settings, store):
    """FR-014, the tester's case S2: a catalog number misread into another
    record's exact number."""
    evidence = json.dumps({"title": "Detroit On The Move Vol. 2", "catno": "URR 020"})
    client, discogs, session = make_client(settings, store, vision_script=[evidence])

    def handler(params):
        if "catno" in params:
            return payloads.search_page([
                payloads.search_result(147130, title="Code-20 - Progressiv Attack",
                                       catno="URR 020"),
            ])
        return payloads.search_page([
            payloads.search_result(34014507, title="Various - Detroit On The Move Vol. 2",
                                   catno="UAR 020"),
        ])
    discogs.search_handler = handler

    body = post_photo(client).json()
    assert [c["release_id"] for c in body["candidates"]] == [34014507]
    assert body["candidates"][0]["agreement"] == "agrees"
    assert body["message"] is None and body["possibilities"] == []

    client.post("/api/add", json={"scan_id": body["scan_id"], "release_id": 34014507})
    (line,) = journal(session)
    assert line["search"]["rungs"][0] == {
        "rung": "catno", "results": 1, "discarded": {"title": 1},
    }
    assert line["search"]["from"] == "candidates"
    # the wrong record was never offered, so it cannot be added
    refused = client.post("/api/add", json={"scan_id": body["scan_id"], "release_id": 147130})
    assert refused.status_code in (403, 409)


def test_lines_written_before_031_still_parse(settings, store):
    from collection_agent.scan.models import ScanCycleOutcome

    old = {"ts": "2026-12-01T02:33:51Z", "seq": 1, "scan_id": "s-1",
           "outcome": "added", "source": "photo", "evidence_kinds": ["barcode"],
           "release_id": 1, "evidence": {"barcode": "720642442524"}}
    entry = ScanCycleOutcome(**old)
    assert entry.search is None
    assert "search" not in json.loads(entry.model_dump_json(exclude_none=True))


def test_the_versioned_route_answers_the_same(settings, tmp_path):
    from tests.fixtures.sectioned import twin_settings

    a, b = twin_settings(settings, tmp_path)
    bodies = []
    for s, path in ((a, "/api/scan"), (b, "/api/scan/v1/scan")):
        sx = make_sectioned(s, vision_script=[NEAR_MISS], search_responses=None)
        looser_only(sx.discogs, RIGHT)
        resp = post_photo_at(sx.client, path)
        assert resp.status_code == 200
        body = resp.json()
        body.pop("scan_id")
        bodies.append(body)
        add_path = path.replace("/scan", "/add") if path == "/api/scan" else "/api/scan/v1/add"
        added = sx.client.post(
            add_path, json={"scan_id": resp.json()["scan_id"], "release_id": 33811686}
        )
        assert added.json()["status"] == "added"
    assert bodies[0] == bodies[1]
    assert [c["release_id"] for c in bodies[1]["possibilities"]] == [33811686]
