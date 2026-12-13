# Tasks: User-context tenancy seam

**Input**: Design documents from `/specs/029-user-context-tenancy-seam/`
**Prerequisites**: plan.md, spec.md (+ Clarifications 2026-11-23), research.md (R1–R13), data-model.md, contracts/ (user-context.md, amendment-017-discogs-consumption-5.md, amendment-scope-per-user.md), quickstart.md

**Tests**: included (house rule — every collection-agent feature ships its tests in the same change; no live API calls). Write each group's tests first and watch them fail before implementing. Characterization tests (T002–T004) are the exception: they must pass **before** any source change and stay unmodified afterwards.

**Standing rule (FR-007)**: no pre-existing test file is modified. If a task seems to require it, stop and record the justification under "Task notes" at the end of this file before touching the test.

**Organization**: grouped by user story. All paths are relative to the repo root.

## Format: `[ID] [P?] [Story] Description`

---

## Phase 1: Setup

- [X] T001 Record the baseline: run `cd collection-agent && pytest` on the unmodified tree and note the passing count under "Task notes" (expected 639). Create the package skeleton `collection-agent/src/collection_agent/tenancy/__init__.py`, `ids.py`, `context.py`, `registry.py` (docstring headers pointing at `specs/029-user-context-tenancy-seam/contracts/user-context.md`, no behavior); confirm the suite still passes.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: pin today's behavior, then build the three primitives every story consumes — the shareable rate budget, the credential strategy, and the tenancy package.

### Characterization — written and committed before any source change

- [X] T002 [P] Token-gate characterization in `collection-agent/tests/unit/test_characterization_token_gate.py`: for every subcommand (`chat`, `sync`, `status`, `serve`, `scan`, `eval-dataset`, `eval-run`) with no `DISCOGS_USER_TOKEN`/`DISCOGS_TOKEN` in the environment and no `.env` read, `cli.main([...])` returns `EXIT_CONFIG` and prints the configuration-error line; capture the exact rendered text as the expected value (research R3 — the text is observed, not assumed).
- [X] T003 [P] Discogs wire characterization in `collection-agent/tests/unit/test_characterization_discogs_wire.py` (`httpx.MockTransport`): the `Authorization`, `User-Agent` and `Accept` headers of a request from `DiscogsClient(settings)`; the single-thread sleep sequences of `RateLimitGovernor` for a low-budget pacing case, a 429 backoff case and a 5xx retry case (injected `sleep_fn`/`rand_fn`); a header-less response leaves `limit`/`remaining` unchanged.
- [X] T004 [P] `serve` startup characterization in `collection-agent/tests/unit/test_characterization_serve_startup.py`, patching only late-bound seams (`collection_agent.discogs.client.DiscogsClient`, `uvicorn.run`, `cli._build_llm_client`): rejected credential → exit 2 + message; identity without username → exit 2 + message; target folder missing → exit 2 + message listing the live folders; success → banner lines (folder name, username, journal path) and `uvicorn.run` called once with the bound host/port; assert the gate order (OpenAI key → identity → username → folder → LLM client built after the Discogs checks).

**Checkpoint**: T002–T004 pass on the unmodified source. Commit them alone.

### Rate budget (research R5)

- [X] T005 [P] Failing unit tests in `collection-agent/tests/unit/test_rate_budget.py`: two governors on one `RateBudget` see each other's header updates; a governor without a budget keeps a private one; a 429 on governor A makes governor B's `before_request` wait for the remainder (injected clock) and the deadline is cleared when A's sleep returns; with a no-op sleep the single-thread sleep sequence equals T003's; many threads hammering one budget leave consistent state and never deadlock; no sleep happens while the lock is held (probe via a sleep function that tries to take the lock).
- [X] T006 Implement `RateBudget` in `collection-agent/src/collection_agent/discogs/ratelimit.py` and give `RateLimitGovernor` an optional `budget` (plus an injectable monotonic clock) with its public interface unchanged; make T005 pass with T003 still green.

### Credential strategy (research R4)

- [X] T007 [P] Failing unit tests in `collection-agent/tests/unit/test_discogs_client_auth.py`: an injected `httpx.Auth` produces the request's `Authorization` and the settings token is not used; default construction sends exactly T003's headers; settings with no token and no `auth` raises `DiscogsAuthError` at construction and sends nothing; an injected `budget` reaches the client's governor; the error text of a 401 contains no credential material for either strategy.
- [X] T008 Add optional `auth` and `budget` parameters to `DiscogsClient.__init__` in `collection-agent/src/collection_agent/discogs/client.py`; build the personal-token strategy there (the `get_secret_value()` call stays in this file — the secrets audit must pass unmodified); make T007 pass with T003 still green.

### Settings and the token gate (research R2, R3, R7)

- [X] T009 [P] Failing unit tests in `collection-agent/tests/unit/test_settings_tenancy.py`: `Settings(_env_file=None)` loads with no Discogs credential; `users_dir` defaults under the component's `data/` directory and honors `COLLECTION_AGENT_USERS_DIR`; the default users root is covered by the repo `.gitignore` `data/` rule and by `collection-agent/.dockerignore` (023 guard precedent).
- [X] T010 In `collection-agent/src/collection_agent/settings.py` make `discogs_user_token` optional and add `users_dir`; in `collection-agent/src/collection_agent/cli.py::main` gate the token right after `load_settings()` reproducing T002's exact output; make T009 pass with T002 still green.

### Tenancy package (research R1, R7–R10)

- [X] T011 [P] Shared two-user test harness in `collection-agent/tests/fixtures/tenancy.py`: a test user directory with two profiles (distinct `FakeDiscogsClient` accounts with different usernames and collections, distinct scan target folders, a marker `httpx.Auth` per user), a registry builder taking stub chat/vision LLMs and a fixed clock, and a helper returning one `TestClient` per user context.
- [X] T012 [P] Failing unit tests in `collection-agent/tests/unit/test_tenancy_ids.py`: grammar accept/reject table; `local` reserved; the SC-009 hostile list (`..`, `../x`, `a/b`, `a\\b`, absolute paths, empty, whitespace, uppercase, over-length, leading hyphen, NUL, `.`) is rejected with `InvalidUserId`, no directory created and no client built; resolved user directory is strictly inside the users root, including when the root is a symlink.
- [X] T013 Implement `collection-agent/src/collection_agent/tenancy/ids.py` (validation, reserved id, user-directory composition with containment check); make T012 pass.
- [X] T014 [P] Failing unit tests in `collection-agent/tests/unit/test_tenancy_context.py`: effective settings match data-model.md's table for both user kinds (the local view **is** the deployment object; a non-implicit view has no token, no username, retention off, per-user paths, profile's folder, correct field types); `new_discogs_client` always carries the user's credential and the shared budget; `activate()` success sets username and folders and is idempotent; each failure raises its typed error, is not cached, and a later success activates; `web_app()` returns the same app object and builds nothing before activation succeeds; no directory exists for a user until their first write; `close()` closes the long-lived client only.
- [X] T015 Implement `collection-agent/src/collection_agent/tenancy/context.py`: `PER_USER_FIELDS`, `UserProfile`, effective-settings construction (the one composition point), `UserContext` with activation and once-built app via the unchanged `web.server.create_web_app`, wiring the context's client factory into `SyncRunner`, `build_web_agent(organize_client_factory=…)` and `WebChat(client_factory=…)`, and `ctx.llm` into both the web agent and the scan app. Resolve `DiscogsClient` late (import inside the factory) so T004's patch point keeps working. Make T014 pass.
- [X] T016 [P] Failing unit tests in `collection-agent/tests/unit/test_tenancy_registry.py`: `local()` and `get(id)` return the same object on repeat calls; twenty threads calling `get` for one new id build exactly one context; `get` with no user directory raises `UnknownUser`; invalid ids raise before the directory is consulted; `dispose` removes and closes one context and leaves the other's in-memory state intact; a fresh `get` after `dispose` starts with empty session state but the same on-disk data; the LLM client factory is called lazily and once; the default LLM handle is the same object as the client.
- [X] T017 Implement `collection-agent/src/collection_agent/tenancy/registry.py`: `ContextRegistry` (lock-guarded map, `local()`, `get()`, `dispose()`, `close()`, `budget`), the user-directory protocol, the LLM handle factory hook, injectable client/sync factories; make T016 pass.

**Checkpoint**: primitives exist and are unit-tested; nothing in the running app uses them yet; the full suite and T002–T004 are green.

---

## Phase 3: User Story 1 — The owner's local workflow is provably unchanged (P1) 🎯 MVP

**Goal**: `serve`/`scan` composed through the local context with no observable difference.

**Independent Test**: the pre-existing suite passes unmodified; the local context's app is byte-equal to the directly composed app over a scripted full cycle; T004 passes unmodified after the recomposition. Live: quickstart SC-002.

### Tests for User Story 1 (write first, watch them fail)

- [X] T018 [P] [US1] Local byte-equality regression in `collection-agent/tests/integration/test_local_context_regression.py` (research R12): drive one scripted cycle — photo scan → candidates → duplicate double-confirm → add → manual search → master versions → supersede 409 → chat turn → propose → confirm → sync trigger → status — through (a) `create_web_app` composed as 028's tests do and (b) `registry.local().web_app()`, with identical fakes and a fixed clock; assert status codes and bodies byte-equal and the two journals line-equal.
- [X] T019 [P] [US1] Local data-location test in `collection-agent/tests/integration/test_local_context_paths.py`: after the T018 cycle through the local context, files exist only at the deployment settings' snapshot path and journal directory; the users root does not exist; a snapshot written by the local context is read identically by `SnapshotStore(settings.snapshot_path)` built the pre-feature way, and the reverse.

### Implementation for User Story 1

- [X] T020 [US1] Recompose `collection-agent/src/collection_agent/cli.py::_cmd_serve` through `ContextRegistry(...).local()`: activation errors mapped to today's messages and `EXIT_CONFIG` in today's order; LLM client built lazily after the Discogs checks; banner unchanged; registry closed in `finally`. Make T018/T019 pass with T004 and `test_cli_serve.py` green and unmodified.
- [X] T021 [US1] Run the full suite; confirm the packaging guards (`test_docker_packaging.py`), secrets audit, cross-import guard, eval read-only guard and page guards pass unmodified; confirm `git diff --stat main -- collection-agent/src/collection_agent/scan collection-agent/src/collection_agent/web` is empty.

**Checkpoint**: the app runs through the seam and nothing observable changed (MVP half one).

---

## Phase 4: User Story 2 — Two users in one process never see each other's data (P1) 🎯 MVP

**Goal**: full data and session isolation between two contexts.

**Independent Test**: the two-user suite below, using the T011 harness.

- [X] T022 [P] [US2] Data isolation in `collection-agent/tests/integration/test_two_user_isolation.py`: both users sync (each snapshot holds only its owner's records and usernames; each sync journal is its own; interrupting A's sync and resuming touches only A's journal); both users scan and add, interleaved (each scan journal holds only its owner's cycles; only the adder's snapshot is marked stale; only the adder's live-writes marker changes; each add went to that user's account and that user's target folder); a user with no snapshot gets the existing "missing" behavior while the other is complete.
- [X] T023 [P] [US2] Session and write-gate isolation in `collection-agent/tests/integration/test_two_user_gates.py`: a release served as a candidate to A is `403 unknown_candidate` for B; a master served to A is `403 unknown_master` for B; A's `scan_id` used by B behaves as an unknown cycle; B confirming or cancelling A's `plan_id` gets `409 no_pending_plan` and A's plan is still confirmable afterwards; each user's `/api/chat/history` and `/api/session` contain only their own entries; duplicate badges reflect only the caller's snapshot and session adds; `collection_url` is built from the caller's username.
- [X] T024 [US2] Fix whatever T022/T023 expose in `collection-agent/src/collection_agent/tenancy/` only (no edits under `scan/` or `web/`); if a defect cannot be fixed without editing those packages, stop and record it under "Task notes" as a plan deviation for owner review.

**Checkpoint**: US1 + US2 together are the MVP — unchanged for the owner, isolated for two users.

---

## Phase 5: User Story 3 — One user's activity or failure never blocks another (P2)

**Goal**: occupancy rules and failures are per user.

**Independent Test**: held-open operations for A while B runs a full cycle; fault injection for A while B runs a full cycle.

- [X] T025 [P] [US3] Per-user occupancy in `collection-agent/tests/integration/test_two_user_occupancy.py` (the hold-open techniques of `test_web_chat_api.py`, `test_scan_server.py` and `test_web_sync_live_write.py`): while A's chat turn is held, B's turn returns 200 and A's second message returns `409 chat_busy`; while B's photo identification is held, A's new scan does not supersede it (B returns 200, B's cycles are not auto-closed) and A's own earlier scan is superseded; while A's sync is held, B's `POST /api/sync` returns 202 and A's second start returns `409 sync_already_running`; B completes a full cycle with all three of A's operations held.
- [X] T026 [P] [US3] Failure isolation in `collection-agent/tests/integration/test_two_user_failures.py`: A's credential rejected at activation → `DiscogsAuthError` for A, B's full cycle succeeds, the registry still serves B; A's target folder missing → `UserActivationError(scan_folder_missing)` carrying A's folder list, no app and no add for A, B unaffected, and A activates once the folder exists; A's LLM raising mid-turn → A's `502 chat_error` with rewind, B's turn fine; A's Discogs add failing → A's `failed` outcome journaled in A's journal only; A's sync failing → A's status `failed`, B's sync `complete`.
- [X] T027 [US3] Fix whatever T025/T026 expose, in `collection-agent/src/collection_agent/tenancy/` only (same deviation rule as T024).

**Checkpoint**: two users can work at the same time.

---

## Phase 6: User Story 4 — All users share one Discogs rate budget (P2)

**Goal**: every client of every context paces against the registry's budget.

**Independent Test**: real `DiscogsClient`s over `httpx.MockTransport` for two contexts, injected sleep and clock.

- [X] T028 [P] [US4] Shared-budget integration tests in `collection-agent/tests/integration/test_shared_budget_contexts.py`: every client a context hands out (long-lived, sync, folder-move proposal, plan execution) holds the registry's budget object; a low `X-Discogs-Ratelimit-Remaining` on A's response paces B's next request; a 429 for A delays B's request issued during the backoff; with two contexts on concurrent threads against a transport reporting a shrinking budget, zero requests leave either context while remaining ≤ floor and the pacing delay has not elapsed (SC-007); pacing notices reach only the `notify` of the client that waited; in the local context alone, a held sync and a scan search share one budget and both complete.
- [X] T029 [US4] Fix whatever T028 exposes in `collection-agent/src/collection_agent/discogs/ratelimit.py` or `collection-agent/src/collection_agent/tenancy/`, keeping T003 and T005 green.

**Checkpoint**: one budget, verified across contexts.

---

## Phase 7: User Story 5 — The next features have a place to plug in (P3)

**Goal**: credential strategy and LLM handle are substitutable per user with no call-site change.

- [X] T030 [P] [US5] Plug-in proof in `collection-agent/tests/integration/test_tenancy_plugins.py`: with a test `httpx.Auth` for user A only, every request A's flows send (scan search, add, sync pages and enrichment, folder list, move) carries A's authorization and none of B's do; with a recording LLM handle factory for A only, the recorder sees every LLM call of A's chat turns and photo extractions — count equal to the stub LLM's own call log — and zero of B's; with the default factory, `ctx.llm is` the process client and the request payloads equal those of a directly composed app. The test file imports nothing from `scan/` or `web/` internals beyond what 028's tests already use, demonstrating zero call-site edits (SC-008).

**Checkpoint**: D5 and D6 have their attachment points.

---

## Phase 8: Guards, Documents & Validation

- [X] T031 [P] Structural guards in `collection-agent/tests/unit/test_tenancy_guards.py` (research R11): entry-point guard (AST over `cli.py` — a registry's `local` is referenced, `get` and `dispose` are not); no-user-selector guard (walk the routes of a composed app — no path, query, header, cookie or body field named like a user selector; `tenancy` is imported by neither `scan/` nor `web/`); per-user-field guard (AST — the set of source files reading any `PER_USER_FIELDS` attribute equals the pinned list); client-construction guard (inside `tenancy/`, `DiscogsClient(` appears at one site, with `auth=` and `budget=`). Demonstrate each guard's sensitivity by breaking the invariant locally and seeing it fail, before committing (027 precedent).
- [X] T032 [P] Add a short "User contexts" section to `collection-agent/README.md`: what the implicit local user is, that `data/users/` is reserved for other users and unused today, the `COLLECTION_AGENT_USERS_DIR` setting, and that nothing changes in how the owner runs the tool.
- [X] T033 [P] Update `CLAUDE.md` (single-PR convention): 029 as the feature in flight / most recent, summarizing the seam, the zero-diff in `scan/` and `web/`, the effective-settings view and its fail-closed property, the shared budget, the new setting, the test count, and that the informal "029 candidate" (`date_added` recency) takes a later number.
- [X] T034 Final verification: full suite green; record the new test count under "Task notes"; `git diff --stat main -- collection-agent/tests` shows only added files (SC-001); `git diff --stat main -- collection-agent/src` touches only `tenancy/`, `discogs/client.py`, `discogs/ratelimit.py`, `settings.py`, `cli.py`; no new entry in `pyproject.toml` dependencies; every SC in spec.md mapped to a passing test or a quickstart item under "Task notes".
- [X] T035 **Owner-only** live validation: run the quickstart checklist (SC-001, SC-002 a–f, token gate, container) on the real collection and record dates and observations in `specs/029-user-context-tenancy-seam/quickstart.md`.

---

## Dependencies & Execution Order

- **Phase 1 → Phase 2 → stories.** Within Phase 2: T002–T004 first and committed alone; then T005→T006, T007→T008 (T008 needs T006 for the `budget` parameter), T009→T010; T011–T013 can proceed in parallel with those; T014→T015 needs T006, T008, T010, T013; T016→T017 needs T015.
- **US1 (Phase 3)** needs all of Phase 2. **US2–US5** need Phase 2 and the T011 harness; they do not need US1's `_cmd_serve` recomposition and can proceed in parallel with it.
- **US3** builds on the harness use in US2 but is independently testable. **US4** needs only T006, T008, T015, T017. **US5** needs only T015, T017.
- **Phase 8**: T031 after T020 (the entry-point guard inspects the recomposed `cli.py`); T034 last before T035.

### Parallel opportunities

- T002, T003, T004 together (three new files, no source change).
- T005, T007, T009, T011, T012 together once the checkpoint commit is in.
- After Phase 2: T018/T019, T022/T023, T025/T026, T028, T030 are all test-only, in separate files.
- T031, T032, T033 together.

## Implementation Strategy

1. **Pin first** (T001–T004). Nothing else starts until today's behavior is captured and green.
2. **Primitives** (T005–T017), each test-first, each keeping the characterization tests green.
3. **MVP** = US1 + US2 (T018–T024): the owner sees no change and two users are isolated. Stop here and validate before continuing.
4. **US3, US4, US5** add concurrency, the shared budget across contexts, and the plug-in proof — each an independent increment.
5. **Guards, documents, owner validation** (T031–T035).

## Task notes

Implementation 2026-11-29.

- **Test counts**: baseline 639 (T001) → 805 final (T034), +166. No live API calls.
- **T035 (2026-12-01)**: live validation closed on the owner's laptop — every quickstart item recorded in `quickstart.md`, the phone scan-and-add included (release 35955010). The live token gate was not run (it would require editing `.env`); `test_characterization_token_gate.py` covers it. One pre-existing finding recorded there: `POST /api/skip` with an unissued `scan_id` journals a fabricated `no_match` line.
- **FR-007**: zero pre-existing test files modified (`git diff --name-status main -- collection-agent/tests` lists only additions). No exception was needed; the secrets audit passes unmodified.
- **Plan deviations (T024/T027/T029)**: none. Every two-user, occupancy, failure and shared-budget test passed against `tenancy/` as first written; nothing under `scan/`, `web/`, `snapshot/` or `tools/` was edited (`git diff --stat main` for those paths is empty).
- **Source touched**: `tenancy/` (new), `discogs/client.py`, `discogs/ratelimit.py`, `settings.py`, `cli.py`. No dependency added.
- **Additions beyond the task text**: `ContextRegistry(…, budget=…)` is injectable (needed to script the backoff window in T028; data-model.md updated). Overlapping backoffs are tracked per owner so a second 429 can never cancel the first one's window.
- **Test defect found and fixed during T028**: the first version of the concurrency test compared a count against a scheduling-dependent threshold and failed intermittently; it was rewritten around a barrier and passed 40/40 repeated runs. The code under test did not change.
- **T031 guard sensitivity**: each guard was run against a seeded violation and failed as intended — `registry.get(…)` in `cli.py`; a `user_id` query parameter on a web route; a new per-user-field read in `tools/common.py`; `budget=` dropped from the client construction; a `tenancy` import in `web/chat.py`; a `model_copy(update={'discogs_username': …})` in `web/syncrun.py`.
- **Pre-existing finding, not changed (pinned by T003)**: `RateLimitGovernor.after_response` runs for every response, including the 429 itself, and resets the consecutive-429 counter. Back-to-back 429s therefore each sleep the 2 s base delay; the exponential backoff never escalates. 029 keeps this behavior byte-identical; fixing it is a separate decision.

**SC → evidence**

| SC | Evidence |
|---|---|
| SC-001 | Full suite green, 805; no pre-existing test file modified |
| SC-002 | Owner-only — T035, quickstart checklist |
| SC-003 | `tests/integration/test_local_context_regression.py` (22 scripted steps, journal and snapshot byte-equal) |
| SC-004 | `test_two_user_isolation.py`, `test_two_user_gates.py` |
| SC-005 | `test_two_user_occupancy.py` |
| SC-006 | `test_two_user_failures.py` |
| SC-007 | `test_shared_budget_contexts.py`, `tests/unit/test_rate_budget.py` |
| SC-008 | `test_tenancy_plugins.py` |
| SC-009 | `tests/unit/test_tenancy_ids.py` (29 hostile ids), `test_tenancy_registry.py` |
| SC-010 | `tests/unit/test_tenancy_guards.py` (route-input walk + entry-point guard) |
