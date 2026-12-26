"""031 (US5, FR-022–FR-025): a reading that fails says which way it failed
and leaves a line in the session's record."""

from __future__ import annotations

import json

import pytest

from collection_agent.scan.server import READING_DETAIL_MAX

from tests.fixtures.sectioned import make_sectioned
from tests.fixtures.sectioned import post_photo as post_photo_at
from tests.integration.test_scan_server import make_client, post_photo


class APITimeoutError(Exception):
    pass


def lines(session):
    path = session.journal.path
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


CASES = [
    ([RuntimeError("model down")], "vision_unavailable", "unavailable"),
    ([APITimeoutError("Request timed out.")], "vision_timeout", "timeout"),
    (["not json", "nor this"], "vision_unreadable", "unusable"),
]


@pytest.mark.parametrize(("script", "code", "kind"), CASES)
def test_each_kind_has_its_code_and_its_line(settings, store, script, code, kind):
    client, discogs, session = make_client(settings, store, vision_script=script)
    resp = post_photo(client)
    assert resp.status_code == 502
    assert set(resp.json()) == {"error"}
    assert resp.json()["error"]["code"] == code

    (line,) = lines(session)
    assert line["outcome"] == "failed" and line["source"] == "photo"
    assert line["detail"].startswith(f"reading: {kind}: ")
    assert line["evidence_kinds"] == []
    for absent in ("release_id", "evidence", "search", "instance_id"):
        assert absent not in line
    assert discogs.searches == []  # nothing was searched


def test_every_failure_gets_its_own_scan_id(settings, store):
    client, _, session = make_client(
        settings, store,
        vision_script=[RuntimeError("a"), RuntimeError("b"),
                       json.dumps({"artist": "Test Artist", "title": "Test Record"})],
    )
    post_photo(client)
    post_photo(client)
    ok = post_photo(client).json()
    ids = [line["scan_id"] for line in lines(session) if line["outcome"] == "failed"]
    assert len(set(ids)) == 2 and ok["scan_id"] not in ids


def test_a_failed_reading_cannot_be_added_to_or_skipped_twice(settings, store):
    client, discogs, session = make_client(
        settings, store, vision_script=[RuntimeError("model down")]
    )
    post_photo(client)
    failed_id = lines(session)[0]["scan_id"]
    resp = client.post("/api/add", json={"scan_id": failed_id, "release_id": 101})
    assert resp.status_code in (403, 409)
    assert discogs.adds == []
    client.post("/api/skip", json={"scan_id": failed_id})
    assert [line["outcome"] for line in lines(session)] == ["failed"]


def test_the_reason_is_cut_and_never_carries_a_key(settings, store):
    secret = "sk-proj-abcdefghijklmnop1234567890"
    message = f"Incorrect API key provided: {secret}. " + "x" * 600
    client, _, session = make_client(
        settings, store, vision_script=[RuntimeError(message)]
    )
    body = post_photo(client).json()
    (line,) = lines(session)
    reason = line["detail"].removeprefix("reading: unavailable: ")
    assert len(reason) <= READING_DETAIL_MAX
    for text in (line["detail"], body["error"]["message"]):
        assert secret not in text and "abcdefghijklmnop" not in text
        assert "[redacted]" in text


def test_a_bearer_credential_is_redacted_too(settings, store):
    client, _, session = make_client(
        settings, store,
        vision_script=[RuntimeError("401 for Authorization: Bearer abc.DEF-123456789")],
    )
    post_photo(client)
    assert "abc.DEF-123456789" not in lines(session)[0]["detail"]


def test_a_reading_superseded_by_a_newer_scan_journals_nothing(
    settings, store, monkeypatch
):
    """The failure arrives after another scan began: 409, no line."""
    import collection_agent.scan.server as server_module
    from collection_agent.scan.vision import VisionExtractionError

    client, _, session = make_client(settings, store, vision_script=[])

    def fails_after_a_newer_scan_started(llm, settings_, image, mime):
        client.get("/api/search", params={"q": "x"})
        raise VisionExtractionError("model down")

    monkeypatch.setattr(
        server_module, "extract_evidence", fails_after_a_newer_scan_started
    )
    resp = post_photo(client)
    assert resp.status_code == 409
    assert resp.json()["error"]["code"] == "superseded"
    assert lines(session) == []


def test_a_journal_that_cannot_be_written_is_a_loud_500(settings, store, monkeypatch):
    from collection_agent.scan.journal import JournalWriteError

    client, _, session = make_client(
        settings, store, vision_script=[RuntimeError("model down")]
    )

    def broken(entry):
        raise JournalWriteError("disk full")

    monkeypatch.setattr(session.journal, "append", broken)
    resp = post_photo(client)
    assert resp.status_code == 500
    assert resp.json()["error"]["code"] == "journal_error"


def test_the_versioned_route_answers_the_same(settings, tmp_path):
    from tests.fixtures.sectioned import twin_settings

    for script, code, kind in CASES:
        a, b = twin_settings(settings, tmp_path, names=(f"a-{kind}", f"b-{kind}"))
        bodies = []
        for s, path in ((a, "/api/scan"), (b, "/api/scan/v1/scan")):
            sx = make_sectioned(s, vision_script=list(script))
            resp = post_photo_at(sx.client, path)
            assert resp.status_code == 502
            bodies.append(resp.json())
            assert sx.journal_lines()[0]["detail"].startswith(f"reading: {kind}")
        assert bodies[0] == bodies[1]
        assert bodies[0]["error"]["code"] == code
