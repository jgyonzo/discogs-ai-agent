"""Header-driven Discogs rate-limit governor (contracts/discogs-consumption.md §4).

Discogs throttles per source IP over a 60-second moving window and reports
the budget on every response:

    X-Discogs-Ratelimit            total allowed per window
    X-Discogs-Ratelimit-Used       used in the current window
    X-Discogs-Ratelimit-Remaining  remaining in the current window

Policy:
- After every response, ingest the headers.
- Before every request, if the last-known remaining budget is at or below
  the settings-sourced floor, pace: sleep long enough for the moving window
  to free budget instead of slamming into a 429.
- On an actual 429, exponential backoff with jitter (base 2 s, cap 60 s),
  surfacing a "throttled, continuing…" notice — never a failure.

`sleep_fn`/`rand_fn` are injectable so tests never actually sleep.

Shared budget (029, amendment-017-discogs-consumption-5 §4): the numbers
above live in a `RateBudget`. A governor built without one owns a private
budget — the pre-029 behavior. The serving runtime hands ONE budget to
every client of every user, because the allowance is per source IP:
- a header reported on any client's response paces all of them;
- a 429 received by one client holds every client back for the remainder
  of that backoff (shared deadline, removed by the thread that set it);
- state is guarded by the budget's lock, which is NEVER held while
  sleeping;
- notices still go to the `notify` of the client whose request waits.
"""

from __future__ import annotations

import random
import threading
import time
from collections.abc import Callable, Mapping

BACKOFF_BASE_S = 2.0
BACKOFF_CAP_S = 60.0
WINDOW_S = 60.0


class RateBudget:
    """The last-known rate allowance, shareable between governors.

    Holds state only; every decision lives in `RateLimitGovernor`.
    `clock_fn` is injectable so tests can script the backoff window.
    """

    def __init__(self, clock_fn: Callable[[], float] = time.monotonic):
        self._lock = threading.Lock()
        self._clock = clock_fn
        self._limit: int | None = None
        self._remaining: int | None = None
        self._consecutive_429 = 0
        # backoffs in progress: owner token -> deadline. Each owner removes
        # only its own entry, so overlapping 429s never cancel each other.
        self._backoffs: dict[object, float] = {}

    @property
    def limit(self) -> int | None:
        with self._lock:
            return self._limit

    @property
    def remaining(self) -> int | None:
        with self._lock:
            return self._remaining


class RateLimitGovernor:
    def __init__(
        self,
        floor: int = 2,
        notify: Callable[[str], None] | None = None,
        sleep_fn: Callable[[float], None] = time.sleep,
        rand_fn: Callable[[], float] = random.random,
        budget: RateBudget | None = None,
    ):
        self.floor = max(0, floor)
        self._notify = notify or (lambda _msg: None)
        self._sleep = sleep_fn
        self._rand = rand_fn
        self.budget = budget if budget is not None else RateBudget()

    # -- observability -----------------------------------------------------
    @property
    def limit(self) -> int | None:
        return self.budget.limit

    @property
    def remaining(self) -> int | None:
        return self.budget.remaining

    # -- lifecycle hooks ----------------------------------------------------
    def before_request(self) -> None:
        """Wait out a backoff another client is serving, then pace when the
        known remaining budget is at/below the floor."""
        budget = self.budget
        with budget._lock:
            deadlines = budget._backoffs.values()
            wait = (max(deadlines) - budget._clock()) if deadlines else 0.0
        if wait > 0:
            self._notify(
                f"Discogs is throttling this connection; waiting {wait:.1f}s…"
            )
            self._sleep(wait)

        with budget._lock:
            limit, remaining = budget._limit, budget._remaining
        if remaining is None or limit is None:
            return  # no signal yet — first request
        if remaining > self.floor:
            return
        # The window is a 60 s moving average: one request's budget frees up
        # roughly every WINDOW_S / limit seconds. Sleep enough slots to climb
        # back above the floor (bounded — this is pacing, not backoff).
        slots = (self.floor - remaining) + 1
        delay = min((WINDOW_S / max(limit, 1)) * slots, 10.0)
        self._notify(
            f"rate limit budget low ({remaining}/{limit}); "
            f"pacing {delay:.1f}s…"
        )
        self._sleep(delay)

    def after_response(self, headers: Mapping[str, str]) -> None:
        """Ingest X-Discogs-Ratelimit* headers (case-insensitive mapping)."""
        limit = _int_header(headers, "X-Discogs-Ratelimit")
        remaining = _int_header(headers, "X-Discogs-Ratelimit-Remaining")
        budget = self.budget
        with budget._lock:
            if limit is not None:
                budget._limit = limit
            if remaining is not None:
                budget._remaining = remaining
            budget._consecutive_429 = 0

    def on_429(self) -> float:
        """Exponential backoff with jitter; returns the delay actually slept.
        The backoff is published on the budget so other clients wait it out
        too; this thread clears it when its own sleep returns (so a sleep
        that does not advance the clock never makes it wait twice)."""
        budget = self.budget
        token = object()
        with budget._lock:
            budget._consecutive_429 += 1
            delay = min(
                BACKOFF_BASE_S * (2 ** (budget._consecutive_429 - 1)),
                BACKOFF_CAP_S,
            )
            delay = delay * (0.5 + self._rand() / 2)  # jitter in [0.5x, 1.0x]
            budget._backoffs[token] = budget._clock() + delay
        self._notify(f"throttled by Discogs (429), continuing in {delay:.1f}s…")
        try:
            self._sleep(delay)
        finally:
            with budget._lock:
                budget._backoffs.pop(token, None)
        return delay


def _int_header(headers: Mapping[str, str], name: str) -> int | None:
    # httpx headers are case-insensitive; plain dicts in tests may not be.
    raw = headers.get(name) or headers.get(name.lower())
    if raw is None:
        return None
    try:
        return int(raw)
    except (TypeError, ValueError):
        return None
