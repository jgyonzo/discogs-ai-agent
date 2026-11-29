"""029 T014 — the user context (contracts/user-context.md §3–§6;
data-model.md "Effective settings by user kind")."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import SecretStr

from collection_agent.discogs.client import (
    DiscogsAuthError,
    DiscogsClient,
    PersonalTokenAuth,
)
from collection_agent.tenancy.context import (
    PER_USER_FIELDS,
    UserActivationError,
    UserProfile,
    effective_settings,
)
from collection_agent.tenancy.ids import LOCAL_USER_ID, InvalidUserId

from tests.fixtures.tenancy import (
    ALICE,
    BOB,
    USERNAMES,
    MarkerAuth,
    make_two_users,
)

TOKEN = "test-token-not-real"


# -- effective settings ---------------------------------------------------------


def _owner_settings(settings, tmp_path):
    """Deployment settings as the owner's .env would produce them: token,
    username override, retention on, a non-default folder."""
    return settings.model_copy(
        update={
            "users_dir": tmp_path / "users",
            "discogs_username": "owner_user",
            "scan_retain_photos": True,
            "scan_target_folder_id": 5,
        }
    )


def test_non_implicit_view_overrides_exactly_the_per_user_fields(settings, tmp_path):
    deployment = _owner_settings(settings, tmp_path)
    profile = UserProfile(
        user_id=ALICE, discogs_auth=MarkerAuth(ALICE), scan_target_folder_id=3
    )
    view = effective_settings(deployment, profile)
    base = (tmp_path / "users").resolve() / ALICE

    assert view.discogs_user_token is None
    assert view.discogs_username is None
    assert view.snapshot_path == base / "snapshot.json"
    assert view.scan_journal_dir == base / "scan-sessions"
    assert view.scan_target_folder_id == 3
    assert view.scan_retain_photos is False

    changed = {
        name
        for name in type(deployment).model_fields
        if getattr(view, name) != getattr(deployment, name)
    }
    assert changed == set(PER_USER_FIELDS)
    # the deployment object itself is untouched
    assert deployment.discogs_user_token.get_secret_value() == TOKEN
    assert deployment.scan_retain_photos is True


def test_non_implicit_view_has_the_right_field_types(settings, tmp_path):
    """model_copy(update=…) skips validation: pin the types by hand."""
    view = effective_settings(
        _owner_settings(settings, tmp_path),
        UserProfile(
            user_id=ALICE,
            discogs_auth=MarkerAuth(ALICE),
            scan_target_folder_id="3",  # a sloppy directory must not leak a str
        ),
    )
    assert isinstance(view.snapshot_path, Path)
    assert isinstance(view.scan_journal_dir, Path)
    assert type(view.scan_target_folder_id) is int
    assert type(view.scan_retain_photos) is bool


def test_non_implicit_view_never_contains_the_owners_credential(settings, tmp_path):
    view = effective_settings(
        _owner_settings(settings, tmp_path),
        UserProfile(
            user_id=ALICE, discogs_auth=MarkerAuth(ALICE), scan_target_folder_id=1
        ),
    )
    assert TOKEN not in repr(view)
    assert not any(
        isinstance(getattr(view, name), SecretStr)
        and getattr(view, name).get_secret_value() == TOKEN
        for name in type(view).model_fields
    )
    # fail-closed: a client built from the view WITHOUT the user's own
    # credential cannot fall back to the owner's token
    with pytest.raises(DiscogsAuthError):
        DiscogsClient(view)


def test_effective_settings_rejects_a_hostile_profile_id(settings, tmp_path):
    with pytest.raises(InvalidUserId):
        effective_settings(
            _owner_settings(settings, tmp_path),
            UserProfile(
                user_id="../escape",
                discogs_auth=MarkerAuth("x"),
                scan_target_folder_id=1,
            ),
        )
    assert not (tmp_path / "users").exists()


def test_local_context_settings_are_the_deployment_object(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    local = users.registry.local()
    assert local.settings is users.settings
    assert local.is_local and local.user_id == LOCAL_USER_ID
    assert local.store.path == users.settings.snapshot_path


# -- Discogs access -----------------------------------------------------------------


def test_every_client_carries_the_users_credential_and_the_shared_budget(
    settings, tmp_path
):
    users = make_two_users(settings, tmp_path)
    alice, bob, local = (users.context(u) for u in (ALICE, BOB, LOCAL_USER_ID))

    alice.new_discogs_client()
    alice.client
    bob.new_discogs_client()
    local.new_discogs_client()

    by_user = {}
    for user, user_settings, auth, budget, _notify in users.client_calls:
        by_user.setdefault(user, []).append((user_settings, auth, budget))
    assert set(by_user) == {ALICE, BOB, LOCAL_USER_ID}
    for user_settings, auth, budget in by_user[ALICE]:
        assert auth is users.auths[ALICE]
        assert user_settings is alice.settings
        assert budget is users.registry.budget
    assert by_user[BOB][0][1] is users.auths[BOB]
    # the local user injects no strategy: the client builds the personal
    # token from the deployment settings, exactly as before 029
    assert by_user[LOCAL_USER_ID][0][1] is None
    assert by_user[LOCAL_USER_ID][0][2] is users.registry.budget


def test_real_client_for_a_user_signs_with_that_users_credential(settings, tmp_path):
    """Through the DEFAULT client factory (no fake): a non-implicit user's
    client uses their strategy; the local user's uses the personal token."""
    from collection_agent.tenancy.registry import ContextRegistry
    from tests.fixtures.tenancy import StaticDirectory

    deployment = settings.model_copy(update={"users_dir": tmp_path / "users"})
    auth = MarkerAuth(ALICE)
    registry = ContextRegistry(
        deployment,
        lambda: object(),
        directory=StaticDirectory(
            {ALICE: UserProfile(ALICE, auth, 1)}
        ),
    )
    alice_client = registry.get(ALICE).new_discogs_client()
    local_client = registry.local().new_discogs_client()
    try:
        assert alice_client._http.auth is auth
        assert isinstance(local_client._http.auth, PersonalTokenAuth)
        assert alice_client.governor.budget is registry.budget
        assert local_client.governor.budget is registry.budget
    finally:
        alice_client.close()
        local_client.close()


def test_long_lived_client_is_built_once(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    alice = users.context(ALICE)
    assert alice.client is alice.client
    assert len([c for c in users.client_calls if c[0] == ALICE]) == 1


# -- activation ---------------------------------------------------------------------


def test_activation_sets_identity_and_is_idempotent(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    alice = users.context(ALICE)
    assert not alice.is_active and alice.username is None

    alice.activate()
    assert alice.is_active
    assert alice.username == USERNAMES[ALICE]
    assert alice.folders == {0: "All", 1: "Uncategorized", 3: "Techno"}

    calls_before = len(users.client_calls)
    alice.activate()
    assert len(users.client_calls) == calls_before


class _Flaky:
    """A Discogs client whose identity/folders can be scripted to fail."""

    def __init__(self, identity=None, folders=None, auth_error=False):
        self.identity = {"username": "flaky_user"} if identity is None else identity
        self.folders = (
            [{"id": 1, "name": "Uncategorized"}] if folders is None else folders
        )
        self.auth_error = auth_error
        self.closed = 0

    def get_identity(self):
        if self.auth_error:
            raise DiscogsAuthError("Discogs rejected the token (401).")
        return self.identity

    def get_folders(self, username):
        return self.folders

    def close(self):
        self.closed += 1


def test_rejected_credential_is_typed_not_cached_and_retries(settings, tmp_path):
    flaky = _Flaky(auth_error=True)
    users = make_two_users(settings, tmp_path, fakes={ALICE: flaky})
    alice = users.context(ALICE)

    with pytest.raises(DiscogsAuthError):
        alice.activate()
    assert not alice.is_active
    assert flaky.closed == 1  # the failed attempt released its client

    flaky.auth_error = False  # e.g. the user reconnected their account
    alice.activate()
    assert alice.is_active and alice.username == "flaky_user"


def test_identity_without_username_is_typed(settings, tmp_path):
    users = make_two_users(settings, tmp_path, fakes={ALICE: _Flaky(identity={})})
    with pytest.raises(UserActivationError) as excinfo:
        users.context(ALICE).activate()
    assert excinfo.value.code == "no_username"


def test_non_implicit_user_never_falls_back_to_the_owners_username(
    settings, tmp_path
):
    """The local user may fall back to DISCOGS_USERNAME; another user's
    view carries none, so a missing identity can never resolve to the
    owner's account."""
    owner = settings.model_copy(update={"discogs_username": "owner_user"})
    users = make_two_users(
        owner,
        tmp_path,
        fakes={ALICE: _Flaky(identity={}), LOCAL_USER_ID: _Flaky(identity={})},
    )
    with pytest.raises(UserActivationError):
        users.context(ALICE).activate()
    local = users.registry.local()
    local.activate()
    assert local.username == "owner_user"


def test_missing_target_folder_is_typed_carries_folders_and_retries(
    settings, tmp_path
):
    flaky = _Flaky(folders=[{"id": 0, "name": "All"}, {"id": 4, "name": "Jazz"}])
    users = make_two_users(
        settings, tmp_path, fakes={ALICE: flaky}, target_folders={ALICE: 9}
    )
    alice = users.context(ALICE)

    with pytest.raises(UserActivationError) as excinfo:
        alice.activate()
    assert excinfo.value.code == "scan_folder_missing"
    assert excinfo.value.folders == {0: "All", 4: "Jazz"}
    assert "9" in str(excinfo.value)
    assert not alice.is_active

    flaky.folders.append({"id": 9, "name": "Created Later"})
    alice.activate()
    assert alice.is_active


# -- the user's app -----------------------------------------------------------------


def test_web_app_is_built_once_and_only_after_activation(settings, tmp_path):
    users = make_two_users(
        settings, tmp_path, fakes={ALICE: _Flaky(auth_error=True)}
    )
    alice = users.context(ALICE)
    with pytest.raises(DiscogsAuthError):
        alice.web_app()
    assert alice.scan_session is None and alice.web_chat is None
    assert alice.sync_runner is None

    bob = users.context(BOB)
    app = bob.web_app()
    assert bob.web_app() is app
    assert bob.is_active
    assert bob.scan_session is not None
    assert bob.web_chat is not None and bob.sync_runner is not None


def test_each_context_has_its_own_app_and_session_objects(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    alice, bob = users.context(ALICE), users.context(BOB)
    assert alice.web_app() is not bob.web_app()
    assert alice.scan_session is not bob.scan_session
    assert alice.web_chat is not bob.web_chat
    assert alice.sync_runner is not bob.sync_runner
    assert alice.web_chat.agent.session is not bob.web_chat.agent.session
    assert alice.store.path != bob.store.path
    assert alice.scan_session.journal.path.parent == alice.settings.scan_journal_dir
    assert bob.scan_session.journal.path.parent == bob.settings.scan_journal_dir


def test_llm_handle_feeds_both_the_agent_and_the_scan_app(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    alice = users.context(ALICE)
    alice.web_app()
    assert alice.llm is users.llms[ALICE]
    assert alice.web_chat.agent.llm is users.llms[ALICE]


def test_nothing_is_written_until_the_users_first_write(settings, tmp_path):
    users = make_two_users(settings, tmp_path)
    alice = users.context(ALICE)
    alice.activate()
    alice.web_app()
    alice.store.load()
    assert not (tmp_path / "users").exists()


def test_close_releases_the_long_lived_client_only(settings, tmp_path):
    flaky = _Flaky()
    users = make_two_users(settings, tmp_path, fakes={ALICE: flaky})
    alice = users.context(ALICE)
    alice.web_app()
    alice.close()
    assert flaky.closed == 1
    alice.close()  # idempotent
    assert flaky.closed == 1
