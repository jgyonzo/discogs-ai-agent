"""029 T002 — characterization, written BEFORE any source change.

Pins what every subcommand does when no Discogs token is configured:
configuration exit code plus the exact configuration-error line. The text
below was OBSERVED on the pre-029 tree (research R3), not assumed; the
feature makes the token optional in Settings and must reproduce this
output from an explicit gate.
"""

from __future__ import annotations

import pytest

from collection_agent import cli
from collection_agent.settings import Settings

EXPECTED = (
    "configuration error: missing/invalid env: DISCOGS_USER_TOKEN. Set them "
    "in the repo-root .env (see collection-agent/README.md)."
)

COMMANDS = [
    [],  # default command = chat
    ["chat"],
    ["sync"],
    ["sync", "--full"],
    ["status"],
    ["serve"],
    ["scan"],
    ["eval-dataset"],
    ["eval-run"],
    ["eval-run", "--replay", "20260101-000000Z-discogs"],
]


@pytest.mark.parametrize("argv", COMMANDS, ids=lambda a: " ".join(a) or "default")
def test_tokenless_run_exits_config_with_the_same_line(argv, monkeypatch, capsys):
    for var in ("DISCOGS_USER_TOKEN", "DISCOGS_TOKEN"):
        monkeypatch.delenv(var, raising=False)
    # never read the developer's real .env
    monkeypatch.setattr(cli, "load_settings", lambda: Settings(_env_file=None))

    assert cli.main(argv) == cli.EXIT_CONFIG

    printed = " ".join(capsys.readouterr().out.split())  # undo console wrapping
    assert printed == EXPECTED
