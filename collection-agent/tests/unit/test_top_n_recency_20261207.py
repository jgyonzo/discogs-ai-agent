"""Owner replay 5 (2026-12-07): "¿cuál es mi disco más nuevo?" had no tool —
the model repeated `top_n most_expensive` until the rounds ran out and the
app showed a fixed English sentence with an internal term in it."""

from __future__ import annotations

from collection_agent.agent import TOOL_BUDGET_REPLY, AgentSession
from collection_agent.api.chat.language import plain_reply
from collection_agent.snapshot.store import SnapshotStore
from collection_agent.tools.analytics import TopNArgs, make_analytics_tools
from tests.conftest import make_record, make_snapshot


def _top_n(settings, tmp_path, records):
    store = SnapshotStore(tmp_path / "snapshot.json")
    store.save(make_snapshot(records))
    tool = next(t for t in make_analytics_tools(settings, store) if t.name == "top_n")
    return lambda **kw: tool.fn(AgentSession(), TopNArgs(**kw))


def _rec(instance_id, *, date_added, **kw):
    return make_record(instance_id, **kw).model_copy(update={"date_added": date_added})


def _records():
    return [
        _rec(1, title="Viejo", year=1979, date_added="2026-01-05T10:00:00-07:00"),
        _rec(2, title="Nuevo A", year=2023, date_added="2025-03-01T10:00:00-07:00"),
        _rec(3, title="Nuevo B", year=2023, date_added="2025-06-01T10:00:00-07:00"),
        _rec(4, title="Sin año", year=None, date_added="2026-12-07T12:37:00-08:00"),
        # later instant than record 4 although its text sorts earlier
        _rec(5, title="Medio", year=2001, date_added="2026-12-07T21:00:00+00:00"),
        _rec(6, title="Sin fecha", year=1990, date_added=None),
    ]


def test_newest_ranks_by_release_year_and_reports_ties(settings, tmp_path):
    out = _top_n(settings, tmp_path, _records())(basis="newest", n=1)
    assert [i["title"] for i in out["items"]] == ["Nuevo B"]  # added last of the two
    assert "release year" in out["basis"]
    assert "1 more record(s) are also from 2023" in out["ties_note"]
    assert out["excluded_missing_data"] == 1  # the one with no year
    assert out["items"][0]["release_url"].startswith("https://www.discogs.com/release/")


def test_oldest_and_no_tie_note_when_nothing_is_left_out(settings, tmp_path):
    out = _top_n(settings, tmp_path, _records())(basis="oldest", n=2)
    assert [i["title"] for i in out["items"]] == ["Viejo", "Sin fecha"]
    assert "ties_note" not in out


def test_recently_added_compares_instants_not_strings(settings, tmp_path):
    out = _top_n(settings, tmp_path, _records())(basis="recently_added", n=3)
    assert [i["title"] for i in out["items"]] == ["Medio", "Sin año", "Viejo"]
    assert "added" in out["basis"]
    assert out["excluded_missing_data"] == 1  # the one with no date


def test_the_give_up_answer_is_reworded_for_the_app_only():
    assert "tool budget" in TOOL_BUDGET_REPLY  # the terminal's text, unchanged
    es = plain_reply(TOOL_BUDGET_REPLY, "Cuál es mi disco más nuevo?")
    en = plain_reply(TOOL_BUDGET_REPLY, "what is my newest record?")
    assert es == "No pude resolver ese pedido. Probá decirlo de otra manera."
    assert en == "I could not work that one out. Try asking it another way."
    assert plain_reply("Tenés 405 discos.", "hola") == "Tenés 405 discos."


def test_a_ranking_is_the_listing_that_these_refers_to(settings, tmp_path):
    """Owner replay 7: "armar una playlist con estos" right after "mis discos
    más raros" found no previous listing — only filter_records recorded one."""
    store = SnapshotStore(tmp_path / "snapshot.json")
    store.save(make_snapshot(_records()))
    tool = next(t for t in make_analytics_tools(settings, store) if t.name == "top_n")
    session = AgentSession()
    out = tool.fn(session, TopNArgs(basis="recently_added", n=2))
    assert session.last_listing_instance_ids == [i["instance_id"] for i in out["items"]]
    assert len(session.last_listing_instance_ids) == 2


def test_the_prompt_forbids_inventing_a_destination_folder(settings, tmp_path):
    """Owner replay 7: "mover estos a una carpeta" proposed creating a folder
    named after an earlier playlist suggestion."""
    from pathlib import Path

    import collection_agent

    prompt = (Path(collection_agent.__file__).parent / "prompts" / "system.md").read_text()
    assert "never\n   make up a folder name" in prompt
