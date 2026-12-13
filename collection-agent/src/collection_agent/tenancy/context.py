"""User context (029, contracts/user-context.md §3–§6).

One user's slice of the serving runtime: effective settings, Discogs
credential, snapshot store, LLM handle and — once activated — their own
web app with its own scan session, chat and sync runner.

Per-user scan/chat/sync state needs no new mechanism (research R1): the
unchanged `create_web_app` already scopes it to one app instance, so one
app per context gives per-user busy locks, supersede and sync occupancy by
construction. `scan/` and `web/` are not edited and do not import this
package.

This module is the ONE composition point for per-user values
(`effective_settings`) and the ONE place a Discogs client is built for a
user (`default_client_factory`) — both guard-tested.
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

import httpx
from fastapi import FastAPI

from collection_agent.discogs.ratelimit import RateBudget
from collection_agent.scan.journal import ScanJournal
from collection_agent.scan.session import ScanSession
from collection_agent.settings import Settings
from collection_agent.snapshot.store import SnapshotStore
from collection_agent.tenancy.ids import LOCAL_USER_ID, user_dir
from collection_agent.api.compose import mount_sectioned_api
from collection_agent.web.agent_factory import build_web_agent
from collection_agent.web.chat import WebChat
from collection_agent.web.server import create_web_app
from collection_agent.web.syncrun import SyncRunner

# Settings fields that belong to ONE user rather than to the deployment.
# As loaded from the environment they describe the implicit local user;
# `effective_settings` overrides every one of them for anybody else.
PER_USER_FIELDS: tuple[str, ...] = (
    "discogs_user_token",
    "discogs_username",
    "snapshot_path",
    "scan_journal_dir",
    "scan_target_folder_id",
    "scan_retain_photos",
)


@dataclass(frozen=True)
class UserProfile:
    """What the user directory knows about a non-implicit user."""

    user_id: str
    discogs_auth: httpx.Auth
    scan_target_folder_id: int


class UserActivationError(Exception):
    """A user's context could not be activated. `code` is one of
    `no_username` | `scan_folder_missing`; `folders` carries the live
    folder list (id -> name) for `scan_folder_missing`."""

    def __init__(
        self, code: str, message: str, folders: dict[int, str] | None = None
    ):
        super().__init__(message)
        self.code = code
        self.folders = folders or {}


class ClientFactory(Protocol):
    def __call__(
        self,
        settings: Settings,
        *,
        auth: httpx.Auth | None,
        budget: RateBudget,
        notify: Callable[[str], None] | None,
    ) -> Any: ...


def default_client_factory(
    settings: Settings,
    *,
    auth: httpx.Auth | None,
    budget: RateBudget,
    notify: Callable[[str], None] | None,
) -> Any:
    """The real Discogs client: this user's credential, the shared budget.
    The class is looked up at call time (late-bound) so the same patch
    point the CLI tests have always used keeps working."""
    from collection_agent.discogs import client as discogs_client

    return discogs_client.DiscogsClient(
        settings, notify=notify, auth=auth, budget=budget
    )


def effective_settings(deployment: Settings, profile: UserProfile) -> Settings:
    """A non-implicit user's settings: the deployment settings with every
    per-user field overridden. Fail-closed by construction — the result
    carries NO Discogs token and NO username, so nothing built from it can
    act as the implicit local user. (The local user's effective settings
    are the deployment object itself; no copy is made.)"""
    base = user_dir(deployment.users_dir, profile.user_id)
    overrides: dict[str, Any] = {
        "discogs_user_token": None,
        "discogs_username": None,
        "snapshot_path": base / "snapshot.json",
        "scan_journal_dir": base / "scan-sessions",
        "scan_target_folder_id": int(profile.scan_target_folder_id),
        "scan_retain_photos": False,
    }
    assert set(overrides) == set(PER_USER_FIELDS)
    return deployment.model_copy(update=overrides)


class UserContext:
    def __init__(
        self,
        *,
        user_id: str,
        settings: Settings,
        discogs_auth: httpx.Auth | None,
        budget: RateBudget,
        llm_provider: Callable[[], Any],
        client_factory: ClientFactory = default_client_factory,
        run_sync_fn: Callable[..., Any] | None = None,
        notify: Callable[[str], None] | None = None,
        clock: Callable[[], datetime] | None = None,
    ):
        self.user_id = user_id
        self.is_local = user_id == LOCAL_USER_ID
        self.settings = settings
        self.budget = budget
        self.store = SnapshotStore(settings.snapshot_path)
        self.username: str | None = None
        self.folders: dict[int, str] = {}
        self.scan_session: ScanSession | None = None
        self.web_chat: WebChat | None = None
        self.sync_runner: SyncRunner | None = None

        self._auth = discogs_auth
        self._llm_provider = llm_provider
        self._client_factory = client_factory
        self._run_sync_fn = run_sync_fn
        self._notify = notify
        self._clock = clock
        self._lock = threading.RLock()
        self._client: Any = None
        self._llm: Any = None
        self._llm_resolved = False
        self._active = False
        self._app: FastAPI | None = None

    # -- Discogs access -----------------------------------------------------

    def new_discogs_client(
        self, notify: Callable[[str], None] | None = None
    ) -> Any:
        """A client carrying THIS user's credential and the shared budget —
        the only sanctioned way to build one for a user. Callers own it and
        close it (the sync runner and the folder-move tools already do)."""
        return self._client_factory(
            self.settings, auth=self._auth, budget=self.budget, notify=notify
        )

    @property
    def client(self) -> Any:
        """The context's long-lived client (activation + the scan routes)."""
        with self._lock:
            if self._client is None:
                self._client = self.new_discogs_client(notify=self._notify)
            return self._client

    # -- LLM access ---------------------------------------------------------

    @property
    def llm(self) -> Any:
        """This user's LLM access handle; every LLM call made for the user
        goes through it. Resolved once, on first use."""
        with self._lock:
            if not self._llm_resolved:
                self._llm = self._llm_provider()
                self._llm_resolved = True
            return self._llm

    # -- activation (the `serve` startup gates, per user) ---------------------

    @property
    def is_active(self) -> bool:
        return self._active

    def activate(self) -> None:
        """Resolve the identity, list the folders, verify the scan target
        folder. Idempotent once successful; a failure is NOT remembered —
        the client is dropped and the next call starts over. Raises
        DiscogsAuthError or UserActivationError."""
        with self._lock:
            if self._active:
                return
            try:
                client = self.client
                identity = client.get_identity()
                username = (
                    identity.get("username") or self.settings.discogs_username
                )
                if not username:
                    raise UserActivationError(
                        "no_username", "could not resolve the Discogs username"
                    )
                # never trust the snapshot for writes: validate the target
                # folder live
                folders = {
                    f["id"]: f["name"] for f in client.get_folders(username)
                }
                folder_id = self.settings.scan_target_folder_id
                if folder_id not in folders:
                    raise UserActivationError(
                        "scan_folder_missing",
                        f"collection folder id {folder_id} does not exist "
                        "on Discogs",
                        folders=folders,
                    )
            except BaseException:
                self._drop_client()
                raise
            self.username = username
            self.folders = folders
            self._active = True

    # -- the user's web app ---------------------------------------------------

    def web_app(self) -> FastAPI:
        """This user's app, built once by the unchanged `create_web_app`
        from this context's own collaborators. Activates first, so no app —
        and therefore no add — exists for a user whose folder is invalid."""
        with self._lock:
            if self._app is not None:
                return self._app
            self.activate()
            settings = self.settings
            if self._clock is None:
                session = ScanSession(
                    ScanJournal(
                        settings.scan_journal_dir, ScanSession.new_session_id()
                    )
                )
            else:
                session = ScanSession(
                    ScanJournal(
                        settings.scan_journal_dir,
                        ScanSession.new_session_id(self._clock),
                    ),
                    clock=self._clock,
                )
            llm = self.llm
            sync_runner = SyncRunner(
                settings,
                self.store,
                client_factory=self.new_discogs_client,
                run_sync_fn=self._run_sync_fn,
            )
            agent = build_web_agent(
                settings,
                self.store,
                llm,
                sync_starter=sync_runner.start,
                organize_client_factory=self.new_discogs_client,
            )
            web_chat = WebChat(
                agent, settings, self.store, client_factory=self.new_discogs_client
            )
            app = create_web_app(
                settings=settings,
                llm_client=llm,
                discogs_client=self.client,
                store=self.store,
                scan_session=session,
                username=self.username,
                web_chat=web_chat,
                sync_runner=sync_runner,
            )
            # 030: the sectioned, versioned API on the SAME app — per-user
            # values are handed over here, so nothing under api/ reads them
            mount_sectioned_api(
                app,
                store=self.store,
                scan_session=session,
                web_chat=web_chat,
                sync_runner=sync_runner,
                username=self.username,
                scan_folder_id=settings.scan_target_folder_id,
                client_factory=self.new_discogs_client,
                web_app_dir=settings.web_app_dir,
                user_id=self.user_id,
            )
            self.scan_session = session
            self.sync_runner = sync_runner
            self.web_chat = web_chat
            self._app = app
            return app

    # -- lifecycle ------------------------------------------------------------

    def close(self) -> None:
        """Release the long-lived client. Does not wait for a running sync:
        its thread is a daemon with its own client, and the sync journal
        makes the work resumable (028 research R5)."""
        with self._lock:
            self._drop_client()

    def _drop_client(self) -> None:
        client, self._client = self._client, None
        close = getattr(client, "close", None)
        if close:
            close()
