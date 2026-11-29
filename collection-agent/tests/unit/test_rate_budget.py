"""029 T005 — the shareable rate budget (research R5;
amendment-017-discogs-consumption-5 §4).

Discogs throttles per source IP, so every client of the serving runtime
paces against ONE budget. Governors stay per client (their own notify and
sleep); only the numbers are shared.
"""

from __future__ import annotations

import threading

import pytest

from collection_agent.discogs.ratelimit import RateBudget, RateLimitGovernor

HEADERS_LOW = {"X-Discogs-Ratelimit": "60", "X-Discogs-Ratelimit-Remaining": "1"}
HEADERS_OK = {"X-Discogs-Ratelimit": "60", "X-Discogs-Ratelimit-Remaining": "40"}


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def _governor(budget=None, **kwargs):
    sleeps: list[float] = []
    notices: list[str] = []
    governor = RateLimitGovernor(
        floor=2,
        notify=notices.append,
        sleep_fn=kwargs.pop("sleep_fn", sleeps.append),
        rand_fn=lambda: 1.0,
        budget=budget,
        **kwargs,
    )
    return governor, sleeps, notices


def test_two_governors_on_one_budget_share_header_updates():
    budget = RateBudget()
    a, a_sleeps, a_notices = _governor(budget)
    b, b_sleeps, b_notices = _governor(budget)

    a.after_response(HEADERS_LOW)  # reported on A's response…
    assert (b.limit, b.remaining) == (60, 1)  # …seen by B

    b.before_request()  # B paces on A's report
    assert b_sleeps == [pytest.approx(2.0)]
    assert b_notices == ["rate limit budget low (1/60); pacing 2.0s…"]
    assert a_sleeps == [] and a_notices == []  # notices go to the waiter only

    b.after_response(HEADERS_OK)
    a.before_request()
    assert a_sleeps == []
    assert a.budget is b.budget is budget


def test_governor_without_a_budget_keeps_a_private_one():
    a, _, _ = _governor()
    b, b_sleeps, _ = _governor()

    a.after_response(HEADERS_LOW)
    assert (b.limit, b.remaining) == (None, None)
    b.before_request()
    assert b_sleeps == []
    assert a.budget is not b.budget


def test_429_on_one_governor_holds_back_the_other_during_the_backoff():
    clock = FakeClock()
    budget = RateBudget(clock_fn=clock)
    b, b_sleeps, b_notices = _governor(budget)

    def a_sleep(delay: float) -> None:
        # another client arrives 0.5s into A's backoff
        clock.now += 0.5
        b.before_request()
        clock.now += delay - 0.5

    a, _, a_notices = _governor(budget, sleep_fn=a_sleep)

    assert a.on_429() == pytest.approx(2.0)
    assert b_sleeps == [pytest.approx(1.5)]  # the remainder of A's backoff
    assert len(b_notices) == 1 and "1.5s" in b_notices[0]
    assert a_notices == ["throttled by Discogs (429), continuing in 2.0s…"]

    # A's sleep returned: the deadline is cleared, nobody waits any more
    b.before_request()
    assert b_sleeps == [pytest.approx(1.5)]


def test_backoff_deadline_is_cleared_by_its_owner_even_with_a_noop_sleep():
    """Every pre-029 test injects a sleep that does not advance time; the
    thread that backed off must not then wait on its own deadline."""
    clock = FakeClock()  # never advances
    a, sleeps, _ = _governor(RateBudget(clock_fn=clock))

    a.on_429()
    a.before_request()
    a.on_429()
    a.before_request()

    assert sleeps == [pytest.approx(2.0), pytest.approx(4.0)]  # backoffs only


def test_overlapping_backoffs_never_cancel_each_other():
    clock = FakeClock()
    budget = RateBudget(clock_fn=clock)
    c, c_sleeps, _ = _governor(budget)
    b, _, _ = _governor(budget, sleep_fn=lambda d: None)

    def a_sleep(delay: float) -> None:
        b.on_429()  # second 429 while A is backing off; B "returns" at once
        # B is done, A is still backing off: a third client must still wait
        c.before_request()

    a, _, _ = _governor(budget, sleep_fn=a_sleep)
    a.on_429()
    assert c_sleeps == [pytest.approx(2.0)]  # the whole of A's remaining window

    # both sleeps returned: nothing is left to wait for
    c.before_request()
    assert c_sleeps == [pytest.approx(2.0)]


def test_single_thread_sequences_match_the_private_budget_behavior():
    shared, shared_sleeps, shared_notices = _governor(RateBudget())
    private, private_sleeps, private_notices = _governor()

    for governor in (shared, private):
        governor.before_request()
        governor.after_response(HEADERS_LOW)
        governor.before_request()
        governor.on_429()
        governor.after_response({})  # the 429 response itself: no headers
        governor.before_request()
        governor.after_response(HEADERS_OK)
        governor.before_request()

    assert shared_sleeps == private_sleeps
    assert shared_notices == private_notices
    assert shared_sleeps == [
        pytest.approx(2.0),  # pacing
        pytest.approx(2.0),  # 429 backoff
        pytest.approx(2.0),  # still low: pacing again
    ]


def test_no_sleep_happens_while_the_budget_lock_is_held():
    budget = RateBudget()
    held: list[bool] = []

    def probing_sleep(_delay: float) -> None:
        free = budget._lock.acquire(blocking=False)
        held.append(not free)
        if free:
            budget._lock.release()

    governor, _, _ = _governor(budget, sleep_fn=probing_sleep)
    governor.after_response(HEADERS_LOW)
    governor.before_request()  # pacing sleep
    governor.on_429()  # backoff sleep

    assert held == [False, False]


def test_many_threads_on_one_budget_stay_consistent_and_never_deadlock():
    budget = RateBudget()
    errors: list[BaseException] = []

    def worker(seed: int) -> None:
        governor = RateLimitGovernor(
            floor=2, sleep_fn=lambda _d: None, rand_fn=lambda: 1.0, budget=budget
        )
        try:
            for i in range(300):
                governor.before_request()
                if (i + seed) % 17 == 0:
                    governor.on_429()
                remaining = (i * 7 + seed) % 61
                governor.after_response(
                    {
                        "X-Discogs-Ratelimit": "60",
                        "X-Discogs-Ratelimit-Remaining": str(remaining),
                    }
                )
        except BaseException as exc:  # noqa: BLE001 — surfaced below
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(n,)) for n in range(16)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert not any(t.is_alive() for t in threads), "deadlock"
    assert errors == []
    assert budget.limit == 60
    assert 0 <= budget.remaining <= 60
