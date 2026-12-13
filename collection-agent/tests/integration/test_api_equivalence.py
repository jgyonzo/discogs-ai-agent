"""030 T068 (US11, SC-005): the same scripted cycle through the existing
routes on one app and through the versioned routes on its twin leaves the
same effects, and every existing response field appears unchanged."""

import json

from tests.fixtures.sectioned import (
    CHAT_SCRIPT,
    LEGACY,
    V1,
    drive_cycle,
    make_sectioned,
    twin_settings,
)

# steps whose v1 body legitimately carries listed additions
ADDITIVE = {"chat", "chat_plan", "history"}


def _contains(v1, legacy, path="$"):
    """Every field of the legacy body is in the v1 body, unchanged."""
    if isinstance(legacy, dict):
        assert isinstance(v1, dict), path
        for key, value in legacy.items():
            assert key in v1, f"{path}.{key} missing"
            _contains(v1[key], value, f"{path}.{key}")
    elif isinstance(legacy, list):
        assert isinstance(v1, list) and len(v1) == len(legacy), path
        for i, (a, b) in enumerate(zip(v1, legacy)):
            _contains(a, b, f"{path}[{i}]")
    else:
        assert v1 == legacy, path


def test_same_effects_and_no_existing_field_changed(settings, tmp_path):
    a, b = twin_settings(settings, tmp_path)
    legacy_app = make_sectioned(a, chat_script=CHAT_SCRIPT)
    v1_app = make_sectioned(b, chat_script=CHAT_SCRIPT)
    legacy = drive_cycle(legacy_app, LEGACY)
    v1 = drive_cycle(v1_app, V1)

    assert [s for s, *_ in v1] == [s for s, *_ in legacy]
    for (step, l_status, l_body), (_, v_status, v_body) in zip(legacy, v1):
        assert v_status == l_status, step
        if step in ADDITIVE:
            _contains(v_body, l_body, step)
        else:
            assert v_body == l_body, step

    # identical writes to Discogs
    assert v1_app.discogs.adds == legacy_app.discogs.adds
    assert v1_app.discogs.moves == legacy_app.discogs.moves
    assert v1_app.discogs.created_folders == legacy_app.discogs.created_folders
    assert v1_app.discogs.searches == legacy_app.discogs.searches
    assert v1_app.discogs.versions_calls == legacy_app.discogs.versions_calls
    # identical journal (same session id and clock in both)
    assert v1_app.journal_lines() == legacy_app.journal_lines()
    assert len(v1_app.journal_lines()) == 2
    # identical snapshot on disk
    assert json.loads(b.snapshot_path.read_text()) == json.loads(a.snapshot_path.read_text())


def test_the_only_additions_are_the_listed_ones(settings, tmp_path):
    a, b = twin_settings(settings, tmp_path)
    legacy = dict((s, body) for s, _, body in drive_cycle(make_sectioned(a, chat_script=CHAT_SCRIPT), LEGACY))
    v1 = dict((s, body) for s, _, body in drive_cycle(make_sectioned(b, chat_script=CHAT_SCRIPT), V1))
    assert set(v1["chat"]) - set(legacy["chat"]) == {"blocks"}
    assert set(v1["chat_plan"]["pending_plan"]) - set(legacy["chat_plan"]["pending_plan"]) == {
        "target_folder_name", "creates_folder",
    }
    assert set(v1["history"]["entries"][0]) - set(legacy["history"]["entries"][0]) == {
        "blocks", "plan_result", "at",
    }
