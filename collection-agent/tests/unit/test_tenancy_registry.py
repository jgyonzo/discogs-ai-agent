"""029 T016 — the context registry (contracts/user-context.md §2)."""

from __future__ import annotations

import threading

import pytest

from collection_agent.tenancy.ids import LOCAL_USER_ID, InvalidUserId
from collection_agent.tenancy.registry import ContextRegistry, UnknownUser

from tests.fixtures.tenancy import ALICE, BOB, make_two_users


def test_local_and_get_return_the_same_object_on_repeat_calls(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    registry = users.registry
    assert registry.local() is registry.local()
    assert registry.get(ALICE) is registry.get(ALICE)
    assert registry.get(ALICE) is not registry.get(BOB)
    assert registry.get(ALICE) is not registry.local()


def test_concurrent_first_use_builds_exactly_one_context(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    barrier = threading.Barrier(20)
    seen = []

    def worker():
        barrier.wait()
        seen.append(users.registry.get(ALICE))

    threads = [threading.Thread(target=worker) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=10)

    assert len(seen) == 20
    assert len({id(c) for c in seen}) == 1
    assert users.directory.lookups == [ALICE]  # resolved once


def test_without_a_directory_every_get_is_unknown(settings, tmp_path):
    """The only configuration 029 ships outside tests: nothing to select."""
    registry = ContextRegistry(
        settings.model_copy(update={"users_dir": tmp_path / "users"}),
        lambda: object(),
    )
    for user_id in (ALICE, "anyone", "0f8fad5b-d9cb-469f-a165-70867728950e"):
        with pytest.raises(UnknownUser):
            registry.get(user_id)
    assert not (tmp_path / "users").exists()


def test_unknown_user_in_a_directory_is_unknown(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    with pytest.raises(UnknownUser):
        users.registry.get("u-carol")
    assert users.directory.lookups == ["u-carol"]


@pytest.mark.parametrize("user_id", ["../x", "", "Alice", LOCAL_USER_ID, None])
def test_invalid_ids_are_rejected_before_the_directory_is_consulted(
    settings, tmp_path, user_id
):
    users = make_two_users(settings, tmp_path)
    with pytest.raises(InvalidUserId):
        users.registry.get(user_id)
    assert users.directory.lookups == []
    assert users.client_calls == []
    assert not (tmp_path / "users").exists()


def test_a_directory_answering_with_another_users_profile_is_refused(
    settings, tmp_path
):
    users = make_two_users(settings, tmp_path)
    users.directory.profiles["u-carol"] = users.directory.profiles[ALICE]
    with pytest.raises(UnknownUser):
        users.registry.get("u-carol")


def test_dispose_ends_one_context_and_leaves_the_other_intact(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    alice, bob = users.context(ALICE), users.context(BOB)
    alice.web_app()
    bob.web_app()
    bob.scan_session.register_candidates([777])
    alice.scan_session.register_candidates([555])

    users.registry.dispose(ALICE)

    assert users.registry.get(BOB) is bob
    assert bob.scan_session.is_known_candidate(777)
    fresh = users.registry.get(ALICE)
    assert fresh is not alice
    fresh.web_app()
    assert not fresh.scan_session.is_known_candidate(555)  # in-memory state ended
    assert fresh.store.path == alice.store.path  # same on-disk location


def test_dispose_of_an_unknown_or_local_id_is_a_noop(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    local = users.registry.local()
    users.registry.dispose("u-nobody")
    users.registry.dispose(LOCAL_USER_ID)
    assert users.registry.local() is local


def test_close_disposes_everything(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    alice, local = users.context(ALICE), users.registry.local()
    users.registry.close()
    assert users.registry.get(ALICE) is not alice
    assert users.registry.local() is not local


def test_llm_client_is_built_lazily_and_once(settings, tmp_path):
    users = make_two_users(settings, tmp_path, per_user_llm=False)
    users.context(ALICE).activate()
    users.registry.local()
    assert users.llm_factory_calls == []  # nothing needed it yet

    assert users.context(ALICE).llm is users.shared_llm
    assert users.context(BOB).llm is users.shared_llm
    assert users.registry.local().llm is users.shared_llm
    assert users.llm_factory_calls == [1]


def test_default_llm_handle_is_the_process_client_itself(settings, tmp_path):
    users = make_two_users(settings, tmp_path, per_user_llm=False)
    alice = users.context(ALICE)
    alice.web_app()
    assert alice.llm is users.shared_llm
    assert alice.web_chat.agent.llm is users.shared_llm


def test_one_budget_for_every_context(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    budgets = {users.context(u).budget for u in (ALICE, BOB, LOCAL_USER_ID)}
    assert budgets == {users.registry.budget}
