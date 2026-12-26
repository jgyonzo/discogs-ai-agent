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

from tests.conftest import make_snapshot


@pytest.fixture()
def filter_tool(settings, store, complete_snapshot):
    store.save(complete_snapshot)
    (tool,) = make_browse_tools(settings, store)
    return tool


def run_filter(tool, criteria, limit=None):
    return tool.fn(AgentSession(), tool.params_model(criteria=criteria, limit=limit))


def test_no_criteria(filter_tool, complete_snapshot):
    res = run_filter(filter_tool, [])
    assert len(complete_snapshot.records) > 0
    assert res["count"] == 0
    assert res["matches"] == []
    assert res["note"] == "no criteria given"


@pytest.mark.parametrize("value", ["all", "todas", "*"])
def test_a_folder_named_everything(filter_tool, value):
    res = run_filter(filter_tool, [{"attribute": "folder", "value": value}])
    assert res["count"] == 0


def test_empty_local_copy_with_records_waiting(store):
    store.save(make_snapshot([]))
    store.mark_stale()
    assert store.load().meta.completeness == Completeness.STALE
    ctx = load_for_serving(store)
    assert ctx.blocked["error"] == "empty_collection"
    assert "contains 0 records" in ctx.blocked["detail"]
