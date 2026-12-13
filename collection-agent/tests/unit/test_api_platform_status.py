"""030 T064 (US7): the collection's state in user-facing terms — every row
of the mapping table (data-model §1.2), counted only when countable."""

import pytest

from collection_agent.models import Completeness

from tests.conftest import make_record, make_snapshot
from tests.fixtures.sectioned import make_sectioned

STATUS = "/api/platform/v1/status"


def _snapshot(completeness=Completeness.COMPLETE):
    return make_snapshot(
        [make_record(11, release_id=101), make_record(12, release_id=102)],
        completeness=completeness,
    )


def _add(sx):
    scan_id = sx.client.get("/api/scan/v1/search", params={"q": "x"}).json()["scan_id"]
    sx.client.post(
        "/api/scan/v1/add",
        json={"scan_id": scan_id, "release_id": 303, "confirm_duplicate": True},
    )
    return sx.session.log[-1].instance_id


def test_missing(settings):
    sx = make_sectioned(settings, snapshot=None)
    body = sx.client.get(STATUS).json()
    assert body["collection"] == {
        "state": "missing", "record_count": None, "synced_at": None, "pending_adds": None,
    }
    assert body["sync"]["state"] == "idle"


def test_current(settings):
    sx = make_sectioned(settings, snapshot=_snapshot())
    assert sx.client.get(STATUS).json()["collection"] == {
        "state": "current", "record_count": 2,
        "synced_at": "2026-07-05T12:00:00Z", "pending_adds": 0,
    }


def test_adds_of_this_session_are_counted_as_pending(settings):
    sx = make_sectioned(settings, snapshot=_snapshot())
    _add(sx)
    _add(sx)
    assert sx.client.get(STATUS).json()["collection"] == {
        "state": "pending_changes", "record_count": 4,
        "synced_at": "2026-07-05T12:00:00Z", "pending_adds": 2,
    }


def test_stale_for_a_reason_this_session_cannot_count_is_unknown_not_a_guess(settings):
    sx = make_sectioned(settings, snapshot=_snapshot(Completeness.STALE))
    assert sx.client.get(STATUS).json()["collection"] == {
        "state": "pending_changes", "record_count": 2,
        "synced_at": "2026-07-05T12:00:00Z", "pending_adds": None,
    }


def test_incomplete(settings):
    sx = make_sectioned(settings, snapshot=_snapshot(Completeness.PARTIAL))
    collection = sx.client.get(STATUS).json()["collection"]
    assert collection["state"] == "incomplete" and collection["record_count"] == 2
    assert collection["pending_adds"] is None


def test_changed_during_sync(settings):
    from types import SimpleNamespace

    sx = make_sectioned(
        settings, snapshot=_snapshot(Completeness.STALE),
        run_sync_fn=lambda *a, **k: SimpleNamespace(completeness=Completeness.STALE),
    )
    sx.client.post("/api/collection/v1/sync")
    sx.runner.join(timeout=10)
    body = sx.client.get(STATUS).json()
    assert body["sync"]["state"] == "stale"
    assert body["collection"]["state"] == "changed_during_sync"


def test_an_add_absorbed_by_a_sync_is_no_longer_pending(settings):
    sx = make_sectioned(settings, snapshot=_snapshot())
    instance_id = _add(sx)
    absorbed = make_snapshot(
        [make_record(11, release_id=101), make_record(12, release_id=102),
         make_record(instance_id, release_id=303)]
    )
    sx.store.save(absorbed)
    assert sx.client.get(STATUS).json()["collection"] == {
        "state": "current", "record_count": 3,
        "synced_at": "2026-07-05T12:00:00Z", "pending_adds": 0,
    }


def test_it_reads_discogs_zero_times_and_is_never_gated(settings):
    sx = make_sectioned(settings, snapshot=_snapshot(), capabilities=lambda: frozenset())
    sx.discogs.get_folders = lambda username: pytest.fail("status must not read Discogs")
    for _ in range(3):
        assert sx.client.get(STATUS).status_code == 200
    assert sx.discogs.searches == [] and sx.discogs.release_fetches == []
