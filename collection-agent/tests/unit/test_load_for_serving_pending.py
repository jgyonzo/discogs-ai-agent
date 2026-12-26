"""031 (agent-tools delta 21): an empty synced copy that changed since is
"records waiting", not "empty collection" — for every tool."""

from __future__ import annotations

import pytest

from collection_agent.agent import AgentSession
from collection_agent.models import Completeness
from collection_agent.tools.common import load_for_serving
from collection_agent.web.agent_factory import build_web_agent

from tests.conftest import make_snapshot


def test_the_three_states_of_an_empty_synced_copy(store):
    store.save(make_snapshot([]))
    assert load_for_serving(store).blocked["error"] == "empty_collection"
    store.save(make_snapshot([], completeness=Completeness.PARTIAL))
    assert load_for_serving(store).blocked["error"] == "empty_collection"
    store.save(make_snapshot([], completeness=Completeness.STALE))
    assert load_for_serving(store).blocked["error"] == "pending_only"


def test_a_copy_with_records_is_served_whatever_its_state(store, complete_snapshot):
    store.save(complete_snapshot)
    store.mark_stale()
    assert load_for_serving(store).blocked is None


def _collection_tools(settings, store):
    agent = build_web_agent(
        settings, store, llm_client=None, sync_starter=lambda: None,
        organize_client_factory=lambda: None,
    )
    return agent, [
        name for name in agent._tools
        if name not in ("start_sync", "snapshot_status", "propose_moves")
    ]


def test_no_tool_reports_an_empty_collection_while_records_wait(settings, store):
    store.save(make_snapshot([]))
    store.mark_stale()
    agent, names = _collection_tools(settings, store)
    assert names, "the registry has collection tools"
    seen = set()
    for name in names:
        tool = agent._tools[name]
        try:
            args = tool.params_model()
        except Exception:
            continue  # needs arguments: covered by its own blocked-path tests
        result = tool.fn(AgentSession(), args)
        assert result.get("error") != "empty_collection", name
        if result.get("error") == "pending_only":
            seen.add(name)
    assert "filter_records" in seen and len(seen) >= 2
