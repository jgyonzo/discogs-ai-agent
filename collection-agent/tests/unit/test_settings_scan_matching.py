"""031 T001: how hard a scan may search is deployment configuration."""

import pytest
from pydantic import ValidationError

from collection_agent.settings import Settings
from collection_agent.tenancy.context import PER_USER_FIELDS


def test_defaults():
    settings = Settings(_env_file=None)
    assert settings.scan_search_budget == 8
    assert settings.scan_tracklist_checks_max == 1


def test_env_override():
    settings = Settings(
        _env_file=None,
        COLLECTION_AGENT_SCAN_SEARCH_BUDGET=3,
        COLLECTION_AGENT_SCAN_TRACKLIST_CHECKS_MAX=0,
    )
    assert settings.scan_search_budget == 3
    assert settings.scan_tracklist_checks_max == 0


def test_a_scan_always_gets_one_search():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, COLLECTION_AGENT_SCAN_SEARCH_BUDGET=0)


def test_they_are_not_per_user_fields():
    assert "scan_search_budget" not in PER_USER_FIELDS
    assert "scan_tracklist_checks_max" not in PER_USER_FIELDS
