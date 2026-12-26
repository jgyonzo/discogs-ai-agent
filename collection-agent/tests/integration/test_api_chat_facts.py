"""031 (US1, agent-tools delta 22): on every turn the chat is told what the
header shows — how many records are synced and how many are waiting — so a
count it states can be the header's count. Tester cases C1 and C2."""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from collection_agent.api.chat.facts import NOT_A_LISTING, PENDING_RULE, facts_line
from collection_agent.models import Completeness

from tests.conftest import make_record, make_snapshot
from tests.fixtures.sectioned import make_sectioned

STATUS = "/api/platform/v1/status"
MESSAGES = "/api/chat/v1/messages"
HEAD = "Collection facts for this turn"


def _snapshot(n=2, completeness=Completeness.COMPLETE):
    return make_snapshot(
        [make_record(10 + i, release_id=100 + i) for i in range(1, n + 1)],
        completeness=completeness,
    )


def _add(sx):
    scan_id = sx.client.get("/api/scan/v1/search", params={"q": "x"}).json()["scan_id"]
    sx.client.post(
        "/api/scan/v1/add",
        json={"scan_id": scan_id, "release_id": 303, "confirm_duplicate": True},
    )


def _facts_sent(sx, request_index=-1):
    request = sx.chat_llm.requests[request_index]
    texts = [m["content"] for m in request["messages"] if m["role"] == "system"]
    (line,) = [
        part for text in texts for part in text.split("\n\n") if part.startswith(HEAD)
    ]
    return line


def _ask(sx, text="cuántos discos tengo?"):
    assert sx.client.post(MESSAGES, json={"text": text}).status_code == 200
    return _facts_sent(sx)


# --- the line, state by state ------------------------------------------------------


def state(kind, record_count=None, pending_adds=None):
    return SimpleNamespace(state=kind, record_count=record_count, pending_adds=pending_adds)


def test_current():
    line = facts_line(state("current", 402, 0))
    assert "holds 402 records and is up to date" in line
    assert "The collection has 402 records; none is waiting for a sync." in line
    assert PENDING_RULE not in line


def test_up_to_date_overrides_what_earlier_turns_said():
    """Live check 2026-12-26: after a sync, "dame lista" was still answered
    "I cannot list them until you sync" from the conversation's own past."""
    assert "no longer holds: look them up again" in facts_line(state("current", 3, 0))


def test_the_line_cannot_stand_in_for_a_listing():
    """Live check 2026-12-26: with the total in hand the model answered
    "here is your list" without calling a tool, and no record was shown."""
    for s in (state("current", 4, 0), state("pending_changes", 5, 3),
              state("pending_changes", 4, None), state("incomplete", 4, None)):
        assert facts_line(s).endswith(NOT_A_LISTING)
    assert "MUST call a tool in this turn" in NOT_A_LISTING
    assert NOT_A_LISTING not in facts_line(state("missing"))


def test_pending_with_a_known_count_gives_the_total_and_its_parts():
    line = facts_line(state("pending_changes", 5, 3))
    assert "synced copy holds 2 records; 3 more records were added" in line
    assert "The collection has 5 records: 2 synced + 3 waiting for a sync." in line
    assert PENDING_RULE in line


def test_the_testers_case_an_empty_sync_then_three_scans():
    line = facts_line(state("pending_changes", 3, 3))
    assert "synced copy holds 0 records; 3 more records were added" in line
    assert "The collection has 3 records" in line


def test_one_pending_record_reads_as_one():
    assert "1 more record was added" in facts_line(state("pending_changes", 3, 1))


@pytest.mark.parametrize("kind", ["pending_changes", "changed_during_sync"])
def test_pending_with_an_unknown_count_never_guesses(kind):
    line = facts_line(state(kind, 402, None))
    assert "how many records were added since is not known" in line
    assert "at least 402 records" in line
    assert PENDING_RULE in line


def test_incomplete_never_passes_for_the_total():
    line = facts_line(state("incomplete", 120, None))
    assert "did not finish: 120 records are synced so far" in line


def test_missing_and_unreadable():
    assert "never been synced" in facts_line(state("missing"))
    assert facts_line(None) == ""


def test_the_line_names_no_attribute_and_no_internal_term():
    for s in (state("current", 4, 0), state("pending_changes", 5, 3),
              state("pending_changes", 4, None), state("incomplete", 4, None),
              state("missing")):
        line = facts_line(s).lower()
        for word in ("snapshot", "stale", "partial", "genre", "folder", "instance",
                     "filter_records"):
            assert word not in line


# --- on the wire ---------------------------------------------------------------------


def test_the_model_receives_what_the_header_shows(settings):
    sx = make_sectioned(settings, snapshot=_snapshot(2), chat_script=[("text", "ok")])
    _add(sx)
    _add(sx)
    _add(sx)
    header = sx.client.get(STATUS).json()["collection"]
    assert (header["record_count"], header["pending_adds"]) == (5, 3)
    line = _ask(sx)
    assert "The collection has 5 records: 2 synced + 3 waiting for a sync." in line


@pytest.mark.parametrize(
    ("snapshot", "expected"),
    [
        (_snapshot(2), "holds 2 records and is up to date"),
        (_snapshot(2, Completeness.STALE), "at least 2 records"),
        (_snapshot(2, Completeness.PARTIAL), "did not finish: 2 records"),
        (None, "never been synced"),
    ],
)
def test_every_state_reaches_the_model(settings, snapshot, expected):
    sx = make_sectioned(settings, snapshot=snapshot, chat_script=[("text", "ok")])
    assert expected in _ask(sx)


def test_it_is_rebuilt_on_every_turn_and_never_stored(settings):
    """Case C2's sequence: the same question before and after the
    collection changed, in one conversation."""
    sx = make_sectioned(
        settings, snapshot=_snapshot(2),
        chat_script=[("text", "a"), ("text", "b"), ("text", "c")],
    )
    assert "The collection has 2 records;" in _ask(sx)
    _add(sx)
    assert "The collection has 3 records: 2 synced + 1 waiting" in _ask(sx)
    sx.store.save(_snapshot(7))  # a sync brought the collection up to date
    line = _ask(sx)
    assert "holds 7 records" in line and "is not known" not in line

    stored = " ".join(str(m.get("content")) for m in sx.web_chat.agent.session.messages)
    assert HEAD not in stored
    assert all(HEAD not in str(e) for e in sx.web_chat.transcript)


def test_the_language_rule_stays_the_last_words_of_the_request(settings):
    sx = make_sectioned(settings, snapshot=_snapshot(2), chat_script=[("text", "ok")])
    _ask(sx, "cuántos discos tengo?")
    last = [m["content"] for m in sx.chat_llm.requests[0]["messages"] if m["role"] == "system"][-1]
    assert last.index(HEAD) < last.rindex("\n\n")
    assert not last.split("\n\n")[-1].startswith(HEAD)


def test_the_tabbed_page_chat_is_untouched(settings):
    sx = make_sectioned(settings, snapshot=_snapshot(2), chat_script=[("text", "ok")])
    sx.client.post("/api/chat", json={"text": "how many?"})
    texts = [m["content"] for m in sx.chat_llm.requests[0]["messages"] if m["role"] == "system"]
    assert not any(HEAD in t for t in texts)


def test_a_failure_reading_the_status_never_fails_the_turn(settings, monkeypatch):
    sx = make_sectioned(settings, snapshot=_snapshot(2), chat_script=[("text", "ok")])
    monkeypatch.setattr(sx.store, "load", lambda: (_ for _ in ()).throw(OSError("disk")))
    resp = sx.client.post(MESSAGES, json={"text": "hola"})
    assert resp.status_code == 200 and resp.json()["reply"] == "ok"


# --- the tester's case C1, end to end ------------------------------------------------


def test_asking_for_the_count_after_an_empty_sync_and_three_scans(settings):
    """The synced copy is empty, three records were scanned in: the tool
    must not report an empty collection, and the model is told the total."""
    sx = make_sectioned(
        settings, snapshot=make_snapshot([]),
        chat_script=[("tool", "filter_records", {"criteria": []}), ("text", "Tenés 3.")],
    )
    for _ in range(3):
        _add(sx)
    assert sx.client.get(STATUS).json()["collection"]["record_count"] == 3

    assert sx.client.post(MESSAGES, json={"text": "cuántos discos tengo?"}).status_code == 200
    assert "The collection has 3 records: 0 synced + 3 waiting" in _facts_sent(sx, 0)
    # what the tool answered, as the model saw it on its second request
    (tool_result,) = [
        m["content"] for m in sx.chat_llm.requests[1]["messages"] if m["role"] == "tool"
    ]
    assert '"pending_only"' in tool_result
    assert "empty_collection" not in tool_result
    assert "Do NOT say the collection is empty" in tool_result
