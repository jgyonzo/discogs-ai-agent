"""Context registry (029, contracts/user-context.md §2).

The only way to reach a user context. Owns the process-wide resources
every context shares: the Discogs rate budget (the allowance is per source
IP) and the LLM client.

Non-implicit users are resolved through an injected user directory. This
feature ships NO production directory, so outside tests `get()` always
raises `UnknownUser` — there is nothing a request could select (FR-008).
"""

from __future__ import annotations

import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any, Protocol

from collection_agent.discogs.ratelimit import RateBudget
from collection_agent.settings import Settings
from collection_agent.tenancy.context import (
    ClientFactory,
    UserContext,
    UserProfile,
    default_client_factory,
    effective_settings,
)
from collection_agent.tenancy.ids import LOCAL_USER_ID, validate_user_id


class UnknownUser(LookupError):
    """No profile exists for this (well-formed) user id."""


class UserDirectory(Protocol):
    def profile(self, user_id: str) -> UserProfile | None: ...


def _same_client(_user_id: str, client: Any) -> Any:
    return client


class ContextRegistry:
    def __init__(
        self,
        settings: Settings,
        llm_client_factory: Callable[[], Any],
        *,
        directory: UserDirectory | None = None,
        llm_handle_factory: Callable[[str, Any], Any] | None = None,
        client_factory: ClientFactory = default_client_factory,
        run_sync_fn: Callable[..., Any] | None = None,
        notify: Callable[[str], None] | None = None,
        clock: Callable[[], datetime] | None = None,
        budget: RateBudget | None = None,
    ):
        """`llm_client_factory` is called lazily, once. `llm_handle_factory`
        maps (user_id, client) to that user's LLM handle — default: the
        client itself. `notify` receives the LOCAL context's pacing notices
        (the serving console); other contexts report to nobody. `budget`:
        the process-wide rate budget every context shares (default: a new
        one; injectable for tests)."""
        self._settings = settings
        self._llm_client_factory = llm_client_factory
        self._directory = directory
        self._llm_handle_factory = llm_handle_factory or _same_client
        self._client_factory = client_factory
        self._run_sync_fn = run_sync_fn
        self._notify = notify
        self._clock = clock
        self.budget = budget if budget is not None else RateBudget()
        self._lock = threading.Lock()
        self._llm_lock = threading.Lock()
        self._llm_client: Any = None
        self._llm_built = False
        self._local: UserContext | None = None
        self._contexts: dict[str, UserContext] = {}

    # -- shared LLM client ------------------------------------------------------

    def _llm_client_once(self) -> Any:
        with self._llm_lock:
            if not self._llm_built:
                self._llm_client = self._llm_client_factory()
                self._llm_built = True
            return self._llm_client

    def _llm_provider(self, user_id: str) -> Callable[[], Any]:
        return lambda: self._llm_handle_factory(user_id, self._llm_client_once())

    # -- contexts -----------------------------------------------------------------

    def local(self) -> UserContext:
        """The implicit local user: the deployment settings as they are,
        the personal token (no injected credential), data at today's paths."""
        with self._lock:
            if self._local is None:
                self._local = UserContext(
                    user_id=LOCAL_USER_ID,
                    settings=self._settings,
                    discogs_auth=None,
                    budget=self.budget,
                    llm_provider=self._llm_provider(LOCAL_USER_ID),
                    client_factory=self._client_factory,
                    run_sync_fn=self._run_sync_fn,
                    notify=self._notify,
                    clock=self._clock,
                )
            return self._local

    def get(self, user_id: str) -> UserContext:
        """The context of a non-implicit user — the same object for as long
        as it lives. Raises InvalidUserId before anything else is touched,
        UnknownUser when the directory has no profile."""
        valid = validate_user_id(user_id)
        with self._lock:
            existing = self._contexts.get(valid)
            if existing is not None:
                return existing
            profile = (
                self._directory.profile(valid)
                if self._directory is not None
                else None
            )
            if profile is None or profile.user_id != valid:
                raise UnknownUser("no such user")
            context = UserContext(
                user_id=valid,
                settings=effective_settings(self._settings, profile),
                discogs_auth=profile.discogs_auth,
                budget=self.budget,
                llm_provider=self._llm_provider(valid),
                client_factory=self._client_factory,
                run_sync_fn=self._run_sync_fn,
                notify=None,
                clock=self._clock,
            )
            self._contexts[valid] = context
            return context

    def dispose(self, user_id: str) -> None:
        """Forget one user's context and release its resources. In-memory
        session state ends; on-disk data stays. Other contexts are
        unaffected. Unknown ids are a no-op."""
        with self._lock:
            context = self._contexts.pop(user_id, None)
        if context is not None:
            context.close()

    def close(self) -> None:
        with self._lock:
            contexts = list(self._contexts.values())
            self._contexts.clear()
            local, self._local = self._local, None
        for context in (*contexts, local):
            if context is not None:
                context.close()
