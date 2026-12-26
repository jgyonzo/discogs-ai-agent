"""031 (US1): asking the chat for the whole collection.

First committed as a characterization of the pre-031 answers — the listing
tool answered zero when asked for everything, and an empty local copy with
records waiting to be synced was reported as an empty collection — and
updated by the commits that correct them
(specs/031-first-tester-round/test-changes.md).
"""

from __future__ import annotations

import pytest

from collection_agent.agent import AgentSession
from collection_agent.models import Completeness
from collection_agent.tools.browse import make_browse_tools
from collection_agent.tools.common import load_for_serving

from tests.conftest import make_record, make_snapshot


@pytest.fixture()
def filter_tool(settings, store, complete_snapshot):
    store.save(complete_snapshot)
    (tool,) = make_browse_tools(settings, store)
    return tool


def run_filter(tool, criteria, limit=None):
    return tool.fn(AgentSession(), tool.params_model(criteria=criteria, limit=limit))


def test_no_criteria_lists_the_whole_collection(filter_tool, complete_snapshot):
    """Was: count 0, "no criteria given" — the tester's "you have 0 records"."""
    res = run_filter(filter_tool, [])
    total = len(complete_snapshot.records)
    assert total > 0
    assert res["count"] == total
    assert len(res["matches"]) == total
    assert res["criteria_applied"] == []
    assert any("whole collection" in n for n in res["criteria_notes"])
    assert "note" not in res  # nothing says "no records matched"


def test_the_criteria_can_be_left_out_altogether(filter_tool, complete_snapshot):
    res = filter_tool.fn(AgentSession(), filter_tool.params_model())
    assert res["count"] == len(complete_snapshot.records)
    assert "criteria" not in filter_tool.params_model.model_json_schema().get("required", [])


def test_the_whole_collection_is_capped_and_says_so(filter_tool, complete_snapshot):
    res = run_filter(filter_tool, [], limit=2)
    assert res["count"] == len(complete_snapshot.records)
    assert len(res["matches"]) == 2
    assert res["truncated"] is True


def test_the_listing_is_parked_for_follow_ups(filter_tool, complete_snapshot):
    session = AgentSession()
    filter_tool.fn(session, filter_tool.params_model())
    assert session.last_listing_instance_ids == [
        r.instance_id for r in complete_snapshot.records
    ]


@pytest.mark.parametrize(
    "value", ["all", "todas", "*", "All", "TODOS", " everything ", "", None, "0"]
)
def test_a_folder_named_everything_is_no_filter(filter_tool, complete_snapshot, value):
    """Was: count 0 — "all" was looked up as a folder and matched nothing."""
    res = run_filter(filter_tool, [{"attribute": "folder", "value": value}])
    assert res["count"] == len(complete_snapshot.records)
    assert res["criteria_applied"] == []
    assert any("whole collection" in n for n in res["criteria_notes"])


def test_everything_as_a_folder_keeps_the_other_criteria(filter_tool):
    res = run_filter(filter_tool, [
        {"attribute": "folder", "value": "todas"},
        {"attribute": "genre", "value": "Jazz"},
    ])
    assert res["count"] == 1
    assert [c["attribute"] for c in res["criteria_applied"]] == ["genre"]


def test_a_folder_is_found_by_its_name(settings, store):
    store.save(make_snapshot([
        make_record(1, folder_id=1), make_record(2, folder_id=3),
        make_record(3, folder_id=3),
    ]))
    (tool,) = make_browse_tools(settings, store)
    by_name = run_filter(tool, [{"attribute": "folder", "value": "techno"}])
    by_id = run_filter(tool, [{"attribute": "folder", "value": "3"}])
    assert by_name["count"] == by_id["count"] == 2
    assert by_name["criteria_applied"] == [
        {"attribute": "folder", "op": "eq", "value": "techno"}
    ]
    both = run_filter(tool, [
        {"attribute": "folder", "op": "in", "value": ["Techno", "Uncategorized"]}
    ])
    assert both["count"] == 3


def test_a_folder_that_does_not_exist_is_not_an_empty_collection(filter_tool):
    res = run_filter(filter_tool, [{"attribute": "folder", "value": "Viaje"}])
    assert res["unknown_folder"] is True
    assert res["count"] == 0
    assert "Techno" in res["folders"] and "Uncategorized" in res["folders"]
    assert "All" not in res["folders"]  # the catch-all is not a folder to name
    assert "NOTHING about how many records" in res["note"]
    assert "NO criteria" in res["note"]


def test_a_real_folder_with_no_records_is_a_plain_zero(settings, store):
    store.save(make_snapshot([make_record(1, folder_id=1)]))
    (tool,) = make_browse_tools(settings, store)
    res = run_filter(tool, [{"attribute": "folder", "value": "Techno"}])
    assert res["count"] == 0
    assert "unknown_folder" not in res


def test_unusable_criteria_alone_still_answer_nothing_evaluable(filter_tool):
    res = run_filter(filter_tool, [{"attribute": "shoe size", "value": 42}])
    assert res["count"] == 0
    assert res["unsupported_criteria"]
    assert res["note"].startswith("no evaluable criteria")


def test_an_empty_local_copy_with_records_waiting_is_not_an_empty_collection(store):
    """Was: `empty_collection`, "contains 0 records" — said right after the
    person had added three records by scanning."""
    store.save(make_snapshot([]))
    store.mark_stale()
    assert store.load().meta.completeness == Completeness.STALE
    blocked = load_for_serving(store).blocked
    assert blocked["error"] == "pending_only"
    assert "Do NOT say the collection is empty" in blocked["detail"]
    assert "start_sync" in blocked["detail"]


def test_a_synced_empty_collection_is_still_reported_as_empty(store):
    store.save(make_snapshot([]))
    blocked = load_for_serving(store).blocked
    assert blocked["error"] == "empty_collection"


def test_the_listing_tool_reports_pending_only(settings, store):
    store.save(make_snapshot([]))
    store.mark_stale()
    (tool,) = make_browse_tools(settings, store)
    assert run_filter(tool, [])["error"] == "pending_only"
