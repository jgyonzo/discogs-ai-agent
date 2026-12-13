# Quickstart: User-context tenancy seam (029)

This feature has no new command and no new screen. "Trying it" means two
things: confirming nothing changed for the owner, and running the tests that
exercise two users in one process.

## Run the suite

```bash
cd collection-agent
pip install -e ".[dev]"     # only if the venv is not set up yet
pytest                      # everything; no live API calls
```

Useful subsets while implementing (file names are indicative; `tasks.md` is
authoritative):

```bash
pytest tests/unit/test_rate_budget.py tests/unit/test_discogs_client_auth.py
pytest tests/unit/test_tenancy_ids.py tests/unit/test_tenancy_guards.py
pytest tests/integration/test_two_user_isolation.py
pytest tests/integration/test_local_context_regression.py
```

## Use the app exactly as before

```bash
python -m collection_agent serve        # or: scan
docker compose --profile collection up collection-agent
```

Same banner, same page, same files under `collection-agent/data/`. No
`data/users/` directory appears: it is created only when a non-implicit user
first writes, and no entry point serves one yet.

## Owner validation checklist

Record the date and any observation next to each item.

- [X] **SC-001** — `pytest` passes. `git diff --stat main -- collection-agent/tests`
      lists only added files (no pre-existing test file modified), or each
      modified file is justified in `tasks.md`.
      *2026-12-01 (owner's laptop, macOS, Python 3.12): 805 passed.*
- [X] **SC-002 (a)** — Before starting, save a listing of the data directory:
      `find collection-agent/data -maxdepth 2 | sort > /tmp/before.txt`.
      *2026-12-01: listing saved (eval/ excluded); snapshot backed up.*
- [X] **SC-002 (b)** — `serve`; from the phone: scan one record and add it.
      The add reaches Discogs, the journal line appears under
      `data/scan-sessions/`, the snapshot is marked stale.
      *2026-12-01, owner's phone over the LAN, session `20261201-023351Z`:
      photo identified (barcode rung tried, free-text rung found it) and added
      — release 35955010 "Milo J – La Vida Era Más Corta", instance
      2210295540; confirmed on Discogs by a live read (folder 1); journal
      line `added` written; snapshot `stale`; live-writes marker bumped;
      photo retained as `data/eval/scan-photos/20261201-023351Z/20261201-023351Z-1.jpg`;
      still no `data/users/`.*
- [X] **SC-002 (c)** — In the Chat tab: ask a question, then ask for a folder
      move, confirm the plan. The move executes; the snapshot is patched in
      place.
      *2026-12-01, driven over the page's HTTP API on 127.0.0.1: question
      answered from the live snapshot (402 records, median value); plan
      "Bomb The Bass – Butterfingers → viaje" (1 move, existing folder)
      confirmed → `ok`, snapshot patched in place, still `complete`; re-confirm
      refused `no_pending_plan`; moved back to Uncategorized the same way.*
- [X] **SC-002 (d)** — In the Collection tab: Sync. Progress shows; the result
      is `complete`. While it runs, a scan on the Scan tab still works.
      *2026-12-01, via `POST /api/sync`: 202, second trigger 409
      `sync_already_running`; progress polled (enrichment n/402); a manual
      search and a chat turn both answered mid-sync; result `complete`
      402/402, no warnings, ~59 requests/min, no 429s. Post-sync folder
      assignments identical to the pre-test snapshot (the round-trip move
      left the collection as it was).*
- [X] **SC-002 (e)** — `find collection-agent/data -maxdepth 2 | sort >
      /tmp/after.txt; diff /tmp/before.txt /tmp/after.txt` shows only the new
      session journal — no `users/` directory, nothing moved or renamed.
      *2026-12-01: only the new session journals (three `serve` runs, incl.
      the phone session); no `users/`.*
- [X] **SC-002 (f)** — Console output during (b)–(d) looks like a pre-feature
      session: same banner, pacing notices only where they appeared before.
      *2026-12-01 (c)–(d): same banner; no pacing or throttling notice on the
      console (the background sync's client prints none, as before 029).*
- [ ] **Token gate** — With `DISCOGS_USER_TOKEN` commented out in `.env`,
      `python -m collection_agent status` prints the same configuration error
      as before and exits 2. Restore the token.
      *Not run live (would require editing `.env`); covered offline by
      `tests/unit/test_characterization_token_gate.py`, which pins the exact
      message and exit code.*
- [X] **Container** — `docker compose run --rm collection-agent status` reads
      the same snapshot as the host run.
      *2026-12-01: image built from this branch; container status identical
      to host status.*

SC-003 through SC-010 are automated; their evidence is the green test run of
the first item.

### Finding during validation (pre-existing, not a 029 change)

`POST /api/skip` with a `scan_id` the server never issued returns 200
`skipped` and journals a fabricated line (`outcome: no_match`,
`source: photo`). Observed 2026-12-01 when a skip was sent with a mistyped
id: session journal `20261201-022143Z.jsonl`, line 1
(`scan_id 20261201-022211Z-1`). Cause: `scan/server.py::skip` falls back to
`_CycleContext("photo", [])` for unknown ids (unchanged since 022/026). The
page always sends issued ids, so only a malformed client triggers it.
Follow-up candidate: refuse unknown ids (409) and journal nothing. The line
was left in place — the journal is append-only.
