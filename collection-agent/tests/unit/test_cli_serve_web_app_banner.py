"""030 T018: `serve` says where the new app is, or how to build it.

The notice goes to STDERR: the stdout banner is pinned byte-for-byte by
029's characterization test, which this file leaves alone.
"""

from collection_agent import cli
from collection_agent.settings import Settings


def _settings(tmp_path, built: bool):
    root = tmp_path / "dist"
    if built:
        root.mkdir()
        (root / "index.html").write_text("<!doctype html>")
    return Settings(_env_file=None, COLLECTION_AGENT_WEB_APP_DIR=root)


def _err(capsys):
    captured = capsys.readouterr()
    assert captured.out == ""
    return " ".join(captured.err.split())


def test_built_app_address_is_printed(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "_lan_urls", lambda port: [f"http://lan-host:{port}/"])
    cli._print_web_app_notice(_settings(tmp_path, built=True), 8022)
    assert _err(capsys) == "New app (conversation-first): http://lan-host:8022/app/"


def test_unbuilt_app_says_how_to_build_it(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(cli, "_lan_urls", lambda port: [f"http://lan-host:{port}/"])
    cli._print_web_app_notice(_settings(tmp_path, built=False), 8022)
    err = _err(capsys)
    assert "new app not built" in err and "npm run build" in err
    assert "http://" not in err
