"""030 T051 (SC-006): answer blocks are built from tool results, never
from assistant text — every id, link and count is traceable."""

import json

from collection_agent.api.chat.blocks import build_blocks, tool_results
from collection_agent.snapshot.store import SnapshotStore

from tests.conftest import make_record, make_snapshot


def _turn(*calls, text="Here they are."):
    """Message list of one turn: each call = (tool name, result payload)."""
    messages = [{"role": "user", "content": "q"}]
    for i, (name, payload) in enumerate(calls):
        messages.append(
            {
                "role": "assistant",
                "content": None,
                "tool_calls": [
                    {"id": f"c{i}", "type": "function",
                     "function": {"name": name, "arguments": "{}"}}
                ],
            }
        )
        messages.append(
            {"role": "tool", "tool_call_id": f"c{i}", "content": json.dumps(payload)}
        )
    messages.append({"role": "assistant", "content": text})
    return messages


def _store(settings, records=None):
    store = SnapshotStore(settings.snapshot_path)
    records = records or [
        make_record(11, release_id=101, title="Alpha EP", folder_id=3).model_copy(
            update={"thumb_url": "https://img.example/101.jpg"}
        ),
        make_record(12, release_id=102, title="Beta LP", year=None),
    ]
    store.save(make_snapshot(records))
    return store


def _entry(instance_id, release_id):
    return {
        "instance_id": instance_id,
        "artist": "LLM-facing artist",
        "title": "LLM-facing title",
        "release_url": f"https://www.discogs.com/release/{release_id}",
    }


def test_records_block_from_a_listing(settings):
    payload = {"count": 7, "truncated": True, "matches": [_entry(11, 101), _entry(12, 102)]}
    [block] = build_blocks(_turn(("filter_records", payload)), _store(settings))
    dump = block.model_dump()
    assert dump["type"] == "records"
    assert dump["count"] == 7 and dump["truncated"] is True
    assert dump["rows"] == [
        {"instance_id": 11, "release_url": "https://www.discogs.com/release/101",
         "title": "Alpha EP", "artists": ["Test Artist"], "year": 1995,
         "folder_id": 3, "folder": "Techno", "thumb_url": "https://img.example/101.jpg"},
        {"instance_id": 12, "release_url": "https://www.discogs.com/release/102",
         "title": "Beta LP", "artists": ["Test Artist"], "year": None,
         "folder_id": 1, "folder": "Uncategorized", "thumb_url": None},
    ]


def test_every_value_is_traceable_to_a_tool_payload_or_the_snapshot(settings):
    store = _store(settings)
    payload = {"count": 2, "truncated": False, "matches": [_entry(11, 101), _entry(12, 102)]}
    text = (
        "See https://www.discogs.com/release/999999 and instance 424242 — "
        "31337 records in total."
    )
    [block] = build_blocks(_turn(("filter_records", payload), text=text), store)
    serialized = block.model_dump_json()
    for invented in ("999999", "424242", "31337", "LLM-facing"):
        assert invented not in serialized
    snapshot = {r.instance_id: r for r in store.load().records}
    for row, entry in zip(block.rows, payload["matches"]):
        assert row.instance_id == entry["instance_id"]
        assert row.release_url == entry["release_url"]
        assert row.title == snapshot[row.instance_id].title
    assert block.count == payload["count"]


def test_the_last_listing_of_the_turn_wins(settings):
    first = {"count": 2, "truncated": False, "matches": [_entry(11, 101), _entry(12, 102)]}
    second = {"items": [_entry(12, 102)], "basis": "rating"}
    [block] = build_blocks(
        _turn(("filter_records", first), ("top_n", second)), _store(settings)
    )
    assert [r.instance_id for r in block.rows] == [12] and block.count == 1


def test_zero_match_fallback_listing(settings):
    payload = {"count": 0, "matches": [], "truncated": False,
               "fallback_matches": [_entry(11, 101)], "fallback_count": 4}
    [block] = build_blocks(_turn(("filter_records", payload)), _store(settings))
    assert block.count == 4 and block.truncated is True
    assert [r.instance_id for r in block.rows] == [11]


def test_rows_gone_from_the_snapshot_or_malformed_are_dropped(settings):
    payload = {"count": 3, "truncated": False, "matches": [
        _entry(11, 101), _entry(77, 707),
        {"instance_id": 12, "title": "no link"},
        {"instance_id": "12", "release_url": "https://www.discogs.com/release/102"},
    ]}
    [block] = build_blocks(_turn(("filter_records", payload)), _store(settings))
    assert [r.instance_id for r in block.rows] == [11]


def test_no_listing_no_blocks(settings):
    store = _store(settings)
    assert build_blocks(_turn(), store) == []
    assert build_blocks(_turn(("aggregate_by", {"buckets": []})), store) == []
    assert build_blocks(_turn(("filter_records", {"count": 0, "matches": []})), store) == []
    assert build_blocks(_turn(("filter_records", {"error": "snapshot_missing"})), store) == []


def test_without_a_snapshot_there_are_no_rows(settings):
    payload = {"count": 1, "truncated": False, "matches": [_entry(11, 101)]}
    assert build_blocks(
        _turn(("filter_records", payload)), SnapshotStore(settings.snapshot_path)
    ) == []


def test_playlist_block_verbatim_and_preferred_over_the_listing(settings):
    listing = {"count": 2, "truncated": False, "matches": [_entry(11, 101), _entry(12, 102)]}
    playlist = {
        "links": [
            {"url": "https://www.youtube.com/watch_videos?video_ids=a,b", "index": 1,
             "video_count": 2, "label": "link 1 — records 1–2 (2 videos)", "records": []},
            {"url": "https://www.youtube.com/watch_videos?video_ids=c", "index": 2,
             "video_count": 1, "label": "link 2 — record 3 (1 videos)", "records": []},
        ],
        "link_count": 2, "total_videos": 3, "covered_record_count": 3,
        "suggested_name": "Techno night",
        "skipped_records": [{"instance_id": 9, "display": "X — Y", "reason": "no_videos"}],
    }
    [block] = build_blocks(
        _turn(("filter_records", listing), ("playlist_links", playlist)), _store(settings)
    )
    assert block.model_dump() == {
        "type": "playlist", "name": "Techno night",
        "links": [
            {"url": "https://www.youtube.com/watch_videos?video_ids=a,b",
             "label": "link 1 — records 1–2 (2 videos)", "video_count": 2},
            {"url": "https://www.youtube.com/watch_videos?video_ids=c",
             "label": "link 2 — record 3 (1 videos)", "video_count": 1},
        ],
        "record_count": 3, "video_count": 3,
        "skipped": [{"display": "X — Y", "reason": "no_videos"}],
    }


def test_a_playlist_with_no_links_falls_back_to_the_listing(settings):
    listing = {"count": 1, "truncated": False, "matches": [_entry(11, 101)]}
    [block] = build_blocks(
        _turn(("filter_records", listing), ("playlist_links", {"links": []})),
        _store(settings),
    )
    assert block.type == "records"


def test_tool_results_pairs_calls_with_results_and_survives_debris():
    messages = _turn(("top_n", {"items": []}))
    messages.insert(1, {"role": "tool", "tool_call_id": "orphan", "content": "{}"})
    messages.append({"role": "tool", "tool_call_id": "c0", "content": "not json"})
    assert tool_results(messages) == [("top_n", {"items": []})]
