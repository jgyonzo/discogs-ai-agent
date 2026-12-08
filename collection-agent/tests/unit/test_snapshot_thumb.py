"""030 T047: optional cover thumbnail address on synced records
(amendment-017-snapshot-schema-2)."""

import json

from collection_agent.models import Snapshot
from collection_agent.registry import build_registry
from collection_agent.snapshot.sync import _record_from_instance
from collection_agent.tools.browse import make_browse_tools

from tests.conftest import make_record, make_snapshot
from tests.fixtures import discogs_payloads as payloads


def test_filled_from_the_listing_the_sync_already_reads():
    item = payloads.instance(1, 101, "Alpha", "Artist")
    item["basic_information"]["thumb"] = "https://img.example/t/101.jpg"
    assert _record_from_instance(item).thumb_url == "https://img.example/t/101.jpg"


def test_empty_or_absent_is_none():
    item = payloads.instance(1, 101, "Alpha", "Artist")
    item["basic_information"]["thumb"] = ""
    assert _record_from_instance(item).thumb_url is None
    item["basic_information"].pop("thumb")
    assert _record_from_instance(item).thumb_url is None


def test_a_snapshot_written_before_the_field_existed_still_loads():
    dump = json.loads(make_snapshot([make_record(1)]).model_dump_json())
    for record in dump["records"]:
        record.pop("thumb_url")
    assert Snapshot.model_validate(dump).records[0].thumb_url is None


def test_it_is_not_an_attribute_and_not_in_tool_payloads(settings, store):
    assert build_registry(settings).resolve("thumb_url") is None
    record = make_record(1).model_copy(update={"thumb_url": "https://img.example/x.jpg"})
    store.save(make_snapshot([record]))
    tools = {t.name: t for t in make_browse_tools(settings, store)}
    from collection_agent.agent import AgentSession

    tool = tools["filter_records"]
    payload = tool.fn(AgentSession(), tool.params_model(criteria=[]))
    assert "img.example" not in json.dumps(payload)
