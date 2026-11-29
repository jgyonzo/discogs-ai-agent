"""029 T009 — deployment settings for the tenancy seam (research R2, R3, R7).

- Deployment settings load WITHOUT any Discogs credential (FR-021): the
  token is the implicit local user's, required by the CLI, not by Settings.
- The per-user data root is the one new setting; its default lives under
  the component's data/ directory so the existing gitignore rule, the
  image build-context exclusion and the 027 bind mount all cover it with
  no packaging change (023 containment-guard precedent).
"""

from __future__ import annotations

from pathlib import Path

import pytest

from collection_agent.settings import Settings

REPO_ROOT = Path(__file__).resolve().parents[3]
COMPONENT_ROOT = REPO_ROOT / "collection-agent"
COMPONENT_DATA = COMPONENT_ROOT / "data"

_DISCOGS_ENV = ("DISCOGS_USER_TOKEN", "DISCOGS_TOKEN", "DISCOGS_USERNAME")


@pytest.fixture()
def bare_env(monkeypatch):
    for var in (*_DISCOGS_ENV, "COLLECTION_AGENT_USERS_DIR"):
        monkeypatch.delenv(var, raising=False)


def test_settings_load_without_any_discogs_credential(bare_env):
    s = Settings(_env_file=None)
    assert s.discogs_user_token is None
    assert s.discogs_username is None


@pytest.mark.parametrize("var", ["DISCOGS_USER_TOKEN", "DISCOGS_TOKEN"])
def test_token_is_still_read_from_either_env_name(bare_env, monkeypatch, var):
    monkeypatch.setenv(var, "env-token-not-real")
    s = Settings(_env_file=None)
    assert s.discogs_user_token.get_secret_value() == "env-token-not-real"
    assert "env-token-not-real" not in repr(s)


def test_users_dir_defaults_under_component_data(bare_env):
    s = Settings(_env_file=None)
    assert s.users_dir == COMPONENT_DATA / "users"
    assert COMPONENT_DATA in Path(s.users_dir).resolve().parents


def test_users_dir_honors_its_env_var(bare_env, monkeypatch, tmp_path):
    monkeypatch.setenv("COLLECTION_AGENT_USERS_DIR", str(tmp_path / "elsewhere"))
    assert Settings(_env_file=None).users_dir == tmp_path / "elsewhere"


def test_default_users_dir_is_covered_by_gitignore_and_dockerignore():
    """Other users' collections are personal data: never trackable, never
    in an image layer. Both existing blanket `data/` rules must cover it."""
    gitignore = [
        line.strip()
        for line in (REPO_ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
    ]
    assert "data/" in gitignore
    assert not [
        line
        for line in gitignore
        if line.startswith("!") and ("collection-agent" in line or "users" in line)
    ]
    dockerignore = [
        line.strip()
        for line in (COMPONENT_ROOT / ".dockerignore")
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert "data/" in dockerignore
