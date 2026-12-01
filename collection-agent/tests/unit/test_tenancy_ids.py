"""029 T012 — user ids and per-user directories (contracts/user-context.md
§1; spec FR-004, SC-009)."""

from __future__ import annotations

import os

import pytest

from collection_agent.tenancy.ids import (
    LOCAL_USER_ID,
    InvalidUserId,
    user_dir,
    validate_user_id,
)

VALID = [
    "a",
    "7",
    "u-alice",
    "user-0001",
    "0f8fad5b-d9cb-469f-a165-70867728950e",  # a UUID
    "a" * 64,
]

HOSTILE = [
    "..",
    ".",
    "../x",
    "../../etc/passwd",
    "a/b",
    "a\\b",
    "/abs/path",
    "/",
    "",
    " ",
    "   ",
    "alice ",
    " alice",
    "Alice",  # uppercase: would collide on a case-insensitive filesystem
    "ALICE",
    "a" * 65,
    "-leading-hyphen",
    "a\x00b",
    "a\nb",
    "alice\n",  # trailing newline must not slip past the pattern
    "a.b",
    "a_b",
    "~",
    "a b",
    "é",
    LOCAL_USER_ID,  # reserved
    None,
    7,
    b"alice",
]


@pytest.mark.parametrize("user_id", VALID)
def test_valid_ids_are_accepted_unchanged(user_id, tmp_path):
    assert validate_user_id(user_id) == user_id
    assert user_dir(tmp_path / "users", user_id) == (tmp_path / "users").resolve() / user_id


@pytest.mark.parametrize("user_id", HOSTILE, ids=repr)
def test_hostile_ids_are_rejected_with_no_filesystem_effect(user_id, tmp_path):
    root = tmp_path / "users"
    with pytest.raises(InvalidUserId):
        validate_user_id(user_id)
    with pytest.raises(InvalidUserId):
        user_dir(root, user_id)
    assert not root.exists()
    assert list(tmp_path.iterdir()) == []


def test_error_message_never_echoes_the_raw_id():
    with pytest.raises(InvalidUserId) as excinfo:
        validate_user_id("../../secret-looking-thing")
    assert "secret-looking-thing" not in str(excinfo.value)


def test_user_dir_creates_nothing(tmp_path):
    root = tmp_path / "users"
    user_dir(root, "u-alice")
    assert not root.exists()


def test_user_dir_is_a_direct_child_of_the_root_even_through_a_symlinked_root(
    tmp_path,
):
    real = tmp_path / "real-users"
    real.mkdir()
    link = tmp_path / "link-users"
    os.symlink(real, link)
    assert user_dir(link, "u-alice") == real.resolve() / "u-alice"


def test_a_user_directory_that_is_a_symlink_elsewhere_is_rejected(tmp_path):
    """Defense in depth: even a well-formed id may not resolve outside the
    users root (e.g. a planted symlink)."""
    root = tmp_path / "users"
    root.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    os.symlink(outside, root / "u-alice")
    with pytest.raises(InvalidUserId):
        user_dir(root, "u-alice")


def test_two_users_never_share_or_nest_directories(tmp_path):
    root = tmp_path / "users"
    a, b = user_dir(root, "u-alice"), user_dir(root, "u-bob")
    assert a != b
    assert a.parent == b.parent == root.resolve()
    assert a not in b.parents and b not in a.parents
