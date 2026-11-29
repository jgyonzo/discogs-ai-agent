"""029 T004 — characterization, written BEFORE any source change.

Pins the `serve` startup gates: their order, their messages, their exit
code, and the success banner. Only LATE-BOUND seams are patched
(`collection_agent.discogs.client.DiscogsClient`, `uvicorn.run`,
`cli._build_llm_client`, `cli._lan_urls`), so the same test must keep
passing unmodified once 029 recomposes `_cmd_serve` through the local user
context.
"""

from __future__ import annotations

import pytest

from collection_agent import cli
from collection_agent.discogs.client import DiscogsAuthError
from collection_agent.settings import Settings

FOLDERS = [
    {"id": 0, "name": "All", "count": 3},
    {"id": 1, "name": "Uncategorized", "count": 3},
    {"id": 7, "name": "Techno", "count": 0},
]


class _FakeClient:
    def __init__(self, events, identity=None, auth_error=False):
        self._events = events
        self._identity = {"username": "owner_user"} if identity is None else identity
        self._auth_error = auth_error
        events.append("client")

    def get_identity(self):
        self._events.append("identity")
        if self._auth_error:
            raise DiscogsAuthError("Discogs rejected the token (401).")
        return self._identity

    def get_folders(self, username):
        self._events.append(f"folders:{username}")
        return FOLDERS

    def close(self):
        self._events.append("close")


@pytest.fixture()
def serve_env(tmp_path, monkeypatch):
    """Settings with an OpenAI key + every late-bound seam recorded."""
    events: list = []
    client_kwargs: dict = {}

    def make_settings(**overrides):
        return Settings(
            _env_file=None,
            DISCOGS_USER_TOKEN="test-token-not-real",
            OPENAI_API_KEY="sk-test-not-real",
            SNAPSHOT_PATH=tmp_path / "snapshot.json",
            COLLECTION_AGENT_SCAN_JOURNAL_DIR=tmp_path / "scan-sessions",
            COLLECTION_AGENT_SCAN_RETENTION_DIR=tmp_path / "scan-photos",
            **overrides,
        )

    def install(**fake_kwargs):
        def factory(*args, **kwargs):
            client_kwargs.update(kwargs)
            return _FakeClient(events, **fake_kwargs)

        monkeypatch.setattr(
            "collection_agent.discogs.client.DiscogsClient", factory
        )

    def fake_llm(settings):
        events.append("llm")
        return object()

    def fake_run(app, host, port, log_level):
        events.append(("uvicorn", host, port, log_level))

    monkeypatch.setattr(cli, "_build_llm_client", fake_llm)
    monkeypatch.setattr(cli, "_lan_urls", lambda port: [f"http://lan-host:{port}/"])
    monkeypatch.setattr("uvicorn.run", fake_run)
    return make_settings, install, events


def _out(capsys) -> str:
    return " ".join(capsys.readouterr().out.split())  # undo console wrapping


def test_missing_openai_key_is_the_first_gate(serve_env, capsys):
    make_settings, install, events = serve_env
    install()
    settings = make_settings().model_copy(update={"openai_api_key": None})

    assert cli._cmd_serve(settings, host=None, port=None) == cli.EXIT_CONFIG
    assert events == []  # no Discogs client was even built
    assert _out(capsys) == (
        "configuration error: OPENAI_API_KEY is not set (needed for photo "
        "evidence extraction and chat)."
    )


def test_rejected_credential_exits_config(serve_env, capsys):
    make_settings, install, events = serve_env
    install(auth_error=True)

    assert cli._cmd_serve(make_settings(), host=None, port=None) == cli.EXIT_CONFIG
    assert events == ["client", "identity", "close"]
    assert _out(capsys) == "Discogs rejected the token (401)."


def test_identity_without_username_exits_config(serve_env, capsys):
    make_settings, install, events = serve_env
    install(identity={})

    assert cli._cmd_serve(make_settings(), host=None, port=None) == cli.EXIT_CONFIG
    assert events == ["client", "identity", "close"]
    assert _out(capsys) == "could not resolve the Discogs username"


def test_username_falls_back_to_the_configured_one(serve_env, capsys):
    make_settings, install, events = serve_env
    install(identity={})

    code = cli._cmd_serve(
        make_settings(DISCOGS_USERNAME="configured_user"), host=None, port=None
    )
    assert code == cli.EXIT_OK
    assert "folders:configured_user" in events
    assert "of configured_user." in _out(capsys)


def test_missing_target_folder_exits_config_listing_live_folders(serve_env, capsys):
    make_settings, install, events = serve_env
    install()

    code = cli._cmd_serve(
        make_settings(COLLECTION_AGENT_SCAN_FOLDER_ID=99), host=None, port=None
    )
    assert code == cli.EXIT_CONFIG
    assert events == ["client", "identity", "folders:owner_user", "close"]
    assert _out(capsys) == (
        "configuration error: collection folder id 99 does not exist on "
        "Discogs (folders: 0=All, 1=Uncategorized, 7=Techno). Set "
        "COLLECTION_AGENT_SCAN_FOLDER_ID to one of them."
    )


def test_success_order_banner_and_bind(serve_env, capsys, tmp_path):
    make_settings, install, events = serve_env
    install()
    settings = make_settings(COLLECTION_AGENT_SCAN_FOLDER_ID=7)

    assert cli._cmd_serve(settings, host=None, port=None) == cli.EXIT_OK

    # gate order: Discogs identity -> folders -> LLM client -> serve -> close
    assert events == [
        "client",
        "identity",
        "folders:owner_user",
        "llm",
        ("uvicorn", settings.scan_host, settings.scan_port, "warning"),
        "close",
    ]
    out = _out(capsys)
    assert out.startswith(
        "Collection page — Scan · Chat · Collection. Adds go to folder "
        "'Techno' (7) of owner_user. Open on your phone (same Wi-Fi): "
        f"http://lan-host:{settings.scan_port}/ session journal: "
    )
    assert out.endswith("· Ctrl-C to stop")
    journal_path = out.split("session journal: ")[1].split(" · Ctrl-C")[0]
    assert journal_path.replace(" ", "").startswith(
        str(tmp_path / "scan-sessions").replace(" ", "")
    )
    assert journal_path.endswith(".jsonl")


def test_host_and_port_overrides_reach_the_server(serve_env, capsys):
    make_settings, install, events = serve_env
    install()

    code = cli._cmd_serve(make_settings(), host="127.0.0.1", port=9000)
    assert code == cli.EXIT_OK
    assert ("uvicorn", "127.0.0.1", 9000, "warning") in events
    assert "http://lan-host:9000/" in _out(capsys)
