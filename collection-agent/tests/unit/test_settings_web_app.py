"""030 T005: where the built app is read from is deployment configuration."""

from pathlib import Path

from collection_agent.settings import Settings
from collection_agent.tenancy.context import PER_USER_FIELDS


def test_default_points_at_the_sibling_components_build_output():
    path = Settings(_env_file=None).web_app_dir
    assert path.parts[-2:] == ("collection-web", "dist")
    component_root = Path(__file__).resolve().parents[2]
    assert path == component_root.parent / "collection-web" / "dist"


def test_env_override(tmp_path):
    assert Settings(
        _env_file=None, COLLECTION_AGENT_WEB_APP_DIR=tmp_path / "built"
    ).web_app_dir == tmp_path / "built"


def test_it_is_not_a_per_user_field():
    assert "web_app_dir" not in PER_USER_FIELDS
