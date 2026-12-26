# Tasks: First external tester round (031)

**Input**: Design documents from `/specs/031-first-tester-round/`
**Prerequisites**: plan.md, spec.md, research.md (R1–R16 + appendix), data-model.md, contracts/, quickstart.md, tester-feedback.md

**Tests**: REQUIRED (spec FR-037). Backend tests use the existing fakes (`tests/fixtures/`, `FakeDiscogsClient`, stub LLM) and the recorded payloads of T003 — no live calls. App tests run without a backend (Vitest + MSW).

**Organization**: by user story. Path roots: `CA = collection-agent/src/collection_agent`, `CT = collection-agent/tests`, `CW = collection-web`.

**Standing rules for every task**

- Additive on the wire: no response field removed or renamed, no status code changed. `candidates[0]` keeps 026's meaning.
- Do NOT edit `CA/scan/static/index.html` (the tabbed page) or `CA/web/server.py`.
- A pre-existing test is changed only when it pins behavior this feature corrects. Each such change goes in the commit that makes the fix and is added to the list in T058 (file, test, old expectation, new expectation, requirement). No test is deleted, skipped or loosened beyond the corrected expectation.
- No image, name, username or address from the tester's material enters the repository. Fixtures are text.
- User-visible text only in `CW/src/platform/i18n/es.ts`; interactive elements only via `CW/src/platform/ui/` primitives; every new error code gets its own wording (existing guards).
- After each backend phase: `cd collection-agent && pytest`. After each app phase: `cd collection-web && npm run check`.
- After any task that changes a v1 response model: regenerate `collection-agent/contracts/collection-api-v1.openapi.json` and `CW/src/platform/api/schema.d.ts` in the same commit.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an incomplete task)
- **[Story]**: US1–US7 and US4b from spec.md

---

## Phase 1: Setup — fixtures and characterization

- [x] T001 Add the two settings in `CA/settings.py`: `scan_search_budget` (`COLLECTION_AGENT_SCAN_SEARCH_BUDGET`, default 8, ≥ 1) and `scan_tracklist_checks_max` (`COLLECTION_AGENT_SCAN_TRACKLIST_CHECKS_MAX`, default 1, ≥ 0); document both in `collection-agent/README.md` and `.env.example`; test in `CT/unit/test_settings_scan_matching.py` (defaults, env override, neither in `PER_USER_FIELDS`)
- [x] T002 [P] Create `CT/fixtures/tester_round/readings.json`: the readings of research.md's appendix (frame, run, evidence fields incl. the tracks read, truth release ids) plus the six controls; and `CT/fixtures/tester_round/__init__.py` with loaders returning `ScanEvidence` objects
- [x] T003 Write `collection-agent/scripts/capture_tester_round.py` (development tool, not shipped in the image, not imported by `src/`): for each reading, runs the search requests of contracts/scan-matching.md §6–§8 and the track-list fetches of §3 against live Discogs and writes each request (endpoint + sorted params) and its response to `CT/fixtures/tester_round/discogs/<hash>.json` with an `index.json`; responses trimmed to the fields the scan consumes (`id`, `title`, `year`, `country`, `format`, `label`, `catno`, `thumb`, `uri`, `master_id`, `pagination.items`; `tracklist[].title` for releases), `thumb` values replaced by a placeholder. Run it from a development session with the test account and commit the output (text only)
- [x] T004 Add `CT/fixtures/tester_round/replay_client.py`: a fake Discogs client answering from T003's index, counting requests, and failing the test loudly on a request that was not recorded
- [x] T005 Characterization (commit BEFORE any source change; all must pass on the unmodified code): `CT/integration/test_characterization_tester_round.py` pins, for every reading of T002, today's first candidate id (or none) and rungs tried — including the six wrong suggestions; `CT/unit/test_characterization_chat_listing.py` pins `filter_records` on empty criteria (`count: 0`, "no criteria given"), on `folder="all"`, and `load_for_serving` on a zero-record stale snapshot (`empty_collection`); `CT/integration/test_characterization_reading_failure.py` pins the 502 body and the absence of a journal line for a failed reading

**Checkpoint**: suite green on unmodified source.

*As built:* the recorded answers are one readable file, `CT/fixtures/tester_round/discogs.json`, keyed by request, and the replay and recording clients live in `CT/fixtures/tester_round/__init__.py`. The characterization is `CT/integration/test_tester_round_matching.py` (21 readings and the 3 right / 7 wrong / 5 nothing tally) and `CT/unit/test_chat_listing_everything.py`. A failed reading's 502 body and the absence of a journal line were already pinned by `test_scan_server.py::TestHonestFailures`, so no third file was added.

---

## Phase 2: Foundational — the matching module (blocks US2, US3, US4b)

- [x] T006 Create `CA/scan/matching.py` with the constants (similarity thresholds, format words, neutral artists, physical carriers) and `normalize_tokens`, `split_result_title`, `compare(read, candidate)` per contracts/scan-matching.md §1–§2; pure functions, standard library only, no import from `scan/server`, `tools`, `api`
- [x] T007 [P] Table test `CT/unit/test_scan_matching_compare.py`: every row of the contract's §2 examples, plus accents, Discogs `(n)`/`*` artist forms, format words ("Breakout 12”", "Smoke EP"), empty and whitespace-only values, numeric-token rule both ways
- [x] T008 Add to `CA/scan/matching.py`: `is_digital_only(formats)` (§5), `judge(evidence, result, rung, exact_catno)` returning verdict/points/basis (§3, without the track-list step), `order_key(...)` (§4), `similarity_to_reading(evidence, result)` (§7)
- [x] T009 [P] Table tests `CT/unit/test_scan_matching_verdict.py` (each row of §3; barcode never contradicted; "Various" neutral on either side; partial catalog hit with zero points; label never decides) and `CT/unit/test_scan_matching_order.py` (points, exact catalog, physical before digital-only, stable on ties; unknown format counts as physical)
- [x] T010 [P] Guard in `CT/unit/test_scan_matching_guards.py`: `scan/matching.py` imports nothing outside the standard library and `scan/models.py`; the thresholds appear in exactly one file; show the guard red on a seeded violation

**Checkpoint**: rules exist and are table-tested; nothing calls them yet; behavior unchanged.

---

## Phase 3: User Story 1 — The chat agrees with the header (P1) 🎯

**Goal**: "how many", "list them", "show all my records" answer from the real collection; pending records are named, never "empty".

**Independent test**: with a five-record snapshot, `filter_records` with no criteria returns `count: 5`; with a zero-record stale snapshot every tool returns `pending_only`; a v1 chat turn carries the facts line.

- [x] T011 [US1] In `CA/tools/browse.py`: make `criteria` optional; empty/absent ⇒ every record under `limit`, `count` = total, `truncated` honest, note stating the whole collection was listed (amendment agent-tools-6 delta 19). Update the tool's argument description. Change the pinned expectation of T005 and any pre-existing test asserting "no criteria given" (list for T058)
- [x] T012 [US1] In `CA/tools/browse.py`: a `folder` criterion whose normalized value is in the fixed "everything" set or equals the snapshot's catch-all folder name is dropped with a note; a `folder` value matching no folder returns `count: 0`, `unknown_folder: true`, `folders: [...]` and the note (delta 20). The "everything" words are a module constant
- [x] T013 [P] [US1] Tests `CT/unit/test_filter_everything.py`: no criteria (under and over `limit`); `folder` = "all", "todas", "*", the catch-all name, mixed case; everything-folder combined with another criterion keeps the other; unknown folder lists the real folders; an existing folder is untouched
- [x] T014 [US1] In `CA/tools/common.py::load_for_serving`: zero records + `stale` ⇒ block `pending_only` with the detail of delta 21; zero records + `complete` keeps `empty_collection`; `partial` zero-record keeps today's behavior. Update T005's pinned expectation
- [x] T015 [P] [US1] Tests `CT/unit/test_load_for_serving_pending.py`: the three zero-record states; `pending_only` reaches every registered tool (parametrized over the registry); the tester's case C1 end to end with the stub LLM in `CT/integration/test_chat_pending_only.py` (empty sync → scan add → ask the count ⇒ the tool result is `pending_only`)
- [x] T016 [US1] Pass the platform state into the chat section: `CA/api/compose.py` hands `mount_chat` a callable built on `api/platform/status.py::collection_state`; `CA/api/chat/routes.py` appends one facts line (synced count; pending adds as a number or "unknown"; state) to the per-turn transient instruction (delta 22). `api/chat` must not import `api/platform` directly (030 guard: sections do not import each other) — the callable is injected
- [x] T017 [P] [US1] Tests `CT/integration/test_api_chat_facts.py`: the facts line is in the request the model receives, matches `GET /api/platform/v1/status` for the same state (current, pending changes with a known count, pending unknown, missing), is never stored in the session messages, and is rebuilt per turn (count changes after a sync between two turns of one conversation — case C2's sequence)
- [x] T018 [US1] In `CA/prompts/system.md` rule 3: scope "never call the same tool twice with the same arguments" to "within one answer". Adjust any prompt-pinning test (list for T058)
- [x] T019 [US1] Development script `collection-agent/scripts/check_chat_counts.py` (not shipped, not imported by `src/`): runs the three questions of SC-002a and the tester's sequence N times against the live model on a temporary snapshot and prints a pass table. Used by T059

**Checkpoint**: US1 testable alone; C1 and C2 covered by automated tests.

---

## Phase 4: User Story 2 — A suggestion never contradicts the photo (P1) 🎯

**Goal**: results that contradict what was read are discarded and the search continues; what is kept is ordered by agreement.

**Independent test**: the "label" and "back sleeve" readings no longer suggest "Code-20", the Chinese-language LP or the country CD; the readings that worked still suggest the same record with one request.

- [x] T020 [US2] In `CA/scan/search.py`: add `find_matches(client, settings, evidence, duplicate_checker) -> MatchResult` (data-model "Match result") implementing the ladder of contracts/scan-matching.md §6 with `judge` and `order_key`: a rung whose results are all discarded counts as empty; "Various Artists" sent as "Various"; the `text` rung skipped when it would repeat `artist_title`'s words; a request counter enforcing `scan_search_budget` in one place. The catalog rungs keep 024's depth; `artist_title` and `text` use the catalog depth as `per_page` so ordering happens before the cap. Candidate construction stays verbatim (019) — matching reads the raw result, the `Candidate` is built by the existing `_candidate_from_result`
- [x] T021 [US2] Label handling (FR-021f): the `catno` rung searches with the label; if it leaves nothing, `catno_no_label` searches without it. Partial catalog hits with zero points are discarded
- [x] T022 [US2] Track-list check (§3): before an exact catalog match is discarded for a contradicting title, fetch the release (`client.get_release`) and compare the title and tracks read with its track titles; at most `scan_tracklist_checks_max` fetches per scan, each counted against the budget; a fetch failure is treated as "no rescue", never as a scan failure
- [x] T023 [US2] `find_candidates` becomes a wrapper returning `(result.candidates, result.more_matches, result.rungs_tried)`; `find_candidates_text` unchanged in signature. Extend `CA/scan/models.py::Candidate` with `agreement` (default `unverified`) and set it from the verdict
- [x] T024 [US2] Wire `CA/scan/server.py` photo handler to `find_matches`; keep registration, supersede and journal behavior; `evidence_kinds` = rungs tried (may now name `catno_no_label`)
- [x] T025 [P] [US2] Tests `CT/integration/test_tester_round_matching.py` over T004's replay client: for each recorded reading, the suggestion is never a contradicted release (SC-003); S1 run 3 and S2 runs suggest the right record; the six controls suggest the right record; a clean catalog match makes exactly one request (invariant 4 + §9); request count ≤ budget for every reading; budget of 1 returns what the first rung left
- [x] T026 [P] [US2] Tests `CT/unit/test_scan_search_ladder.py` with `FakeDiscogsClient`: all-discarded rung continues; barcode match never discarded; label retry; track-list rescue, its cap, and its failure path; `text` rung skip; "Various" mapping; verbatim-field audit still holds for kept candidates
- [x] T027 [US2] Update T005's characterization to the corrected suggestions, and every pre-existing search/server test that pinned "first non-empty rung wins" on contradicting fixtures or 026's field-equality (new `agreement` field) — one entry each in T058's list
- [x] T028 [P] [US2] App: `CW/src/features/scan/model.ts` + `MatchCard.tsx` show the "no pude comprobarlo con tu foto" notice when the suggestion's `agreement` is `unverified` (FR-013); text in the catalog; test in `CW/tests/features/scan-add.test.tsx`

**Checkpoint**: no wrong record is suggested on the recorded readings.

---

## Phase 5: User Story 3 — A physical record gets a physical release (P2)

**Goal**: digital-only releases never outrank a physical one that fits.

**Independent test**: the "front" reading run 1 (catalog matches three digital releases and the vinyl) suggests the vinyl.

- [x] T029 [US3] `Candidate.digital_only` in `CA/scan/models.py`, set at construction from `matching.is_digital_only`, for search results and for `candidates_from_versions` (master versions); ordering already applies it (T008)
- [ ] T030 [P] [US3] Tests: `CT/unit/test_scan_digital_only.py` (flag on every construction path; versions endpoint candidates carry it); extend `test_tester_round_matching.py` — the three "front" readings suggest release 36334363 (SC-004); when every kept result is digital-only they are still returned, flagged
- [ ] T031 [P] [US3] App: `MatchCard.tsx` shows "solo encontré ediciones digitales" when every candidate is digital-only (FR-016); `EditionsSheet.tsx` orders physical editions first and labels digital ones (FR-015); tests in `CW/tests/features/editions.test.tsx`

---

## Phase 6: User Story 4 — The person sees what was read (P2)

**Goal**: the values read are visible on the match card and the how-to-find card; the name field starts from them.

**Independent test**: a scan whose reading has artist and title shows both on the card; "Escribir artista y título" opens with them filled in.

- [ ] T032 [US4] App: `CW/src/features/scan/ReadValues.tsx` — renders artist, title, label, catalog number, barcode from `evidence_summary.fields` under Spanish names from the catalog; values cut at a length cap; tracks and notes not shown; nothing rendered when nothing was read; never markup injection (existing guard)
- [ ] T033 [US4] App: carry the read values on the match and how-to-find items (`model.ts`, `reducer.ts`); `MatchCard.tsx` shows them collapsed behind one control; `HowToFind.tsx` shows them open
- [ ] T034 [US4] App: `HowToFind.tsx` — the name field is prefilled with "artist title" from the reading when present, editable, and submitted as today's typed search (FR-019)
- [ ] T035 [P] [US4] Tests `CW/tests/features/readvalues.test.tsx` and additions to `howtofind.test.tsx`: each field named in Spanish; long value cut; empty reading shows the "no pude leer texto" line instead (FR-020); prefill; editing then searching sends the edited text; text-catalog guard passes

---

## Phase 7: User Story 4b — One wrong letter does not end the search (P2)

**Goal**: when nothing exact survives, looser searches return a list to choose from.

**Independent test**: the "sticker" readings (artist one letter off) end with a list whose first entry is release 33811686, with no pre-selected add.

- [x] T036 [US4b] In `CA/scan/search.py::find_matches`: the looser searches of contracts/scan-matching.md §7 (`title_label`, `title`, `artist`), first non-empty wins, ordered by `similarity_to_reading`, cut to the candidate cap, returned in `MatchResult.possibilities` with kind `looser_search`; within the same budget. Label-only readings (§8) return `label_only` possibilities
- [x] T037 [US4b] `CA/scan/models.py::ScanResponse` gains `possibilities` and `possibilities_kind`; `CA/scan/server.py` registers possibilities in the session allowlist and the cycle's title map exactly like candidates, keeps the scan open, and sets `message` to the existing no-results text when `candidates` is empty (so the tabbed page behaves as for "no results"); no `no_match` line is journaled at scan time when there are possibilities
- [ ] T038 [US4b] Typed name (FR-021d): `find_candidates_text` path in `scan/server.py` — when the free-text search returns nothing, retry with fewer of its words (drop one word at a time from the end, bounded by the budget) and return what is found as `possibilities`
- [ ] T039 [P] [US4b] Tests: extend `test_tester_round_matching.py` — "note" runs 2–3 and "sticker" runs 1–3 list the right record first; "back sleeve" run 2 (title misspelled, artist "Various") returns nothing and the no-results message; invariants 1–3 and 6 of the contract over every reading; SC-004a's automated half (≥ 12 of 15 right as suggestion or in the list, 0 wrong suggestions). `CT/integration/test_scan_possibilities.py`: a possibility can be added through `/api/scan/v1/add` and the legacy `/api/add` (allowlist), duplicate confirmation applies, an unregistered id is refused, an abandoned possibilities scan is auto-closed `skipped`; typed search with one mangled word (case S9)
- [ ] T040 [US4b] Regenerate the published API description and the app's types; update `CT/unit/test_api_openapi_snapshot.py`'s file; `CT/integration/test_api_legacy_unchanged.py` and `test_web_scan_regression.py` must pass without edits (additive fields with defaults) — if either needs an edit, stop and record why in T058
- [ ] T041 [US4b] App: `CW/src/features/scan/Possibilities.tsx` — heading by kind ("No encontré el disco exacto. Puede ser alguno de estos:" / "Solo pude leer el sello. Discos de ese sello:"), rows with cover, artist–title, label, catalog, format, year, the page link, and an add button per row using the existing add flow (duplicate confirmation included); no row pre-selected; the read values (T032) below; "Ninguno de estos" skips. New item kind in `model.ts`/`reducer.ts`/`items.tsx`
- [ ] T042 [P] [US4b] Tests `CW/tests/features/possibilities.test.tsx` + `CW/tests/reducer/scan.test.ts`: both headings; adding a row journals through the same call as a suggestion; no one-tap add of the first row; skip; a response with both lists empty renders how-to-find; MSW fixtures for the two kinds

**Checkpoint**: SC-004a's automated half passes.

---

## Phase 8: User Story 5 — A failed reading says why, once, and is recorded (P2)

**Goal**: one card, the right advice, a journal line.

**Independent test**: a reading that times out returns `vision_timeout`, shows one card offering to retry the same photo, and leaves a `failed` line with `reading: timeout`.

- [ ] T043 [US5] `CA/scan/vision.py`: `VisionExtractionError` gains `kind` (`unavailable` | `timeout` | `unusable`); the provider-failure branch classifies by the caught exception's class name / timeout-ness without importing a provider type into `scan/`; the unparseable-after-retry branch is `unusable`. Tests in `CT/unit/test_scan_vision.py` (new cases only)
- [ ] T044 [US5] `CA/scan/server.py`: map kinds to `vision_unavailable` / `vision_timeout` / `vision_unreadable`; for a failure that is not superseded, issue a scan id and journal `failed` with `detail: "reading: <kind>: <reason cut to 200 chars>"` (amendment scan-journal-2 §1); journal write failure stays a loud 500; retained photo (023) keeps its pending name. `CA/api/scan/routes.py` + `CA/api/errors.py`: the new codes in the v1 error list
- [ ] T045 [P] [US5] Tests `CT/integration/test_scan_reading_failure.py`: each kind → code, journal line shape, no `release_id`, no evidence; superseded failure journals nothing and answers 409; the detail of a failure whose message contains a key-shaped string is still cut and the secrets audit passes; update T005's pinned characterization (T058 list)
- [ ] T046 [US5] App: one card for a failed reading (FR-023): `HowToFind.tsx` takes the failure kind — `unavailable`/`timeout` ⇒ "No pude leer la foto ahora" + "Reintentar" (re-sends the same photo, kept in memory for the open card only) + the other ways; `unreadable` ⇒ "No pude sacar texto de esa foto" + "Sacar otra foto". The generic error line is no longer added for these codes. Wording for the two new codes in `CW/src/platform/api/errors.ts` (error-wording guard)
- [ ] T047 [P] [US5] Tests `CW/tests/features/errors.test.tsx` + `howtofind.test.tsx`: exactly one item is appended per failure; retry re-posts the same file; the photo is not kept after the card is resolved; each code has its own wording; no device storage used (existing guard)

---

## Phase 9: User Story 6 — The app says what to photograph (P3)

- [ ] T048 [P] [US6] Catalog texts in `CW/src/platform/i18n/es.ts`: greeting body gains one sentence (the app reads text — label, back sleeve or barcode work best); the hint ("Probá con la etiqueta, el número de catálogo o el código de barras") for unreadable photos and empty readings
- [ ] T049 [US6] Hint shown on the first failure of a session and not again after a record was added (FR-028): a flag in the scan section's reducer state; tests in `CW/tests/reducer/scan.test.ts` and `CW/tests/features/shell.test.tsx` (greeting); internal-term guard passes

---

## Phase 10: User Story 7 — Editions are editions; session polish (P3)

- [ ] T050 [US7] App: `EditionsSheet.tsx` — "Otras ediciones" lists only versions of the suggestion's master (same `master_id`, plus the on-demand versions); other candidates of the scan go under "Otros resultados", rendered only when non-empty; a suggestion without a master shows only "Otros resultados". Tests in `CW/tests/features/editions.test.tsx` (case S4's shape; same master on another label stays an edition — case S7)
- [ ] T051 [US7] Ownership inside a session (research R12): `CA/scan/session.py` records `baseline_complete` at its first add and `own_marker` after each add (reading the store's live-writes marker); `CA/scan/search.py::snapshot_duplicate_checker` trusts a `stale` snapshot's absence iff `baseline_complete` and the store's current marker equals `own_marker`; `scan/server.py` passes what the checker needs. The store is read through its existing public methods only
- [ ] T052 [P] [US7] Tests `CT/unit/test_duplicate_session_trust.py`: complete → add → next card `not_in_collection`; another live write in between (a chat move, a second session) → `unknown`; snapshot partial or stale before the first add → `unknown`; restart (new session) → `unknown`; own adds still `in_collection`; 028 addendum 5's no-double-count still holds. `test_duplicate_session_reconcile.py` and `test_web_duplicate_after_sync.py` pass unmodified
- [ ] T053 [US7] Moved records: `CA/api/chat/extras.py` remembers the moved instance ids per plan result; `CA/api/chat/models.py::PlanResultInfo` and the confirm response gain `moved_instance_ids` (amendment chat-api-v1); regenerate the description and types. Tests in `CT/integration/test_api_chat_v1.py` (new cases) and `test_api_plan_from_scans.py` (new cases)
- [ ] T054 [US7] App: `SessionCard.tsx` hides "Moverlo/Moverlos" for adds whose instance id is in a plan result's `moved_instance_ids`, including after a reload (history); tests in `CW/tests/features/session.test.tsx`

---

## Phase 11: Journal trace, eval safety, polish

- [x] T055 Journal `search` field (amendment scan-journal-2 §2): `CA/scan/models.py::ScanCycleOutcome.search` optional; `scan/server.py` stores the match trace on the cycle context and writes it on the outcome line (added, skipped, no_match); tests in `CT/unit/test_scan_journal.py` (new cases: shape, absent on pre-031 lines, old lines still parse) and one integration assertion that the tester-round cases are diagnosable from the journal alone (rungs, discarded counts by reason)
- [ ] T056 [P] Eval safety: `CT/integration/test_eval_harness.py` and `CT/unit/test_eval_replay.py` pass; add `CT/integration/test_eval_matching_parity.py` — the eval path and the server path produce the same first candidate for the same evidence and payloads (FR-034/036); the 023 read-only guard still sweeps `eval/` clean; `eval/` has zero edits unless a results field is needed, in which case it is additive and recorded
- [ ] T057 [P] App pass: every new string is in the catalog, no internal term (guard), every new control is a primitive (44 px), new components covered by the structure guard; `npm run check` and `npm run build`
- [ ] T058 Write `specs/031-first-tester-round/test-changes.md`: every pre-existing test changed (file, test, old expectation, new expectation, requirement), and the count of new tests per component; confirm no test was deleted or skipped (SC-009)
- [ ] T059 Live checks from a development session with credentials, results recorded in quickstart.md with date: SC-002a (three questions × 10), SC-001/SC-002 (the tester's sequence × 10), SC-004a (five frames × 3 through the real reading and the built code), requests per scan
- [ ] T060 [P] Docs and governance: `collection-agent/README.md` (settings, matching summary, journal fields), `collection-web/README.md`, `docs/collection_app_guide.md` (what to photograph; possibilities list; known limitations updated), `CLAUDE.md` current-feature block, roadmap note if any D-item is affected (none expected)
- [ ] T061 Owner validation (owner-only): the checklist in quickstart.md, including the eval replay before/after (SC-005) and handing the app to one new person (SC-008)

---

## Dependencies & execution order

- Phase 1 → Phase 2 → everything else. T005 is committed before T006.
- **US1 (Phase 3)** depends only on Phase 1; it can be built in parallel with Phases 2 and 4.
- **US2 (Phase 4)** needs Phase 2. **US3 (Phase 5)** needs T020. **US4b (Phase 7)** needs Phase 4 and, for the app list, T032 (US4).
- **US4 (Phase 6)**, **US5 (Phase 8)**, **US6 (Phase 9)** are independent of the matching work.
- **US7**: T050 needs T029 only for the digital label; T051–T054 are independent.
- T040 and T053 regenerate the published description; do them in order to avoid conflicts in the same file.
- Phase 11 last; T059 needs everything built; T061 needs T059.

## Parallel opportunities

- T002 with T001; T007, T009, T010 after their module tasks.
- Phase 3 (chat) alongside Phases 2 and 4 (scan): disjoint files.
- App tasks T028, T031, T032–T035 alongside backend tasks of the same phases once the response fields exist in the regenerated types.
- T056, T057, T060 together.

## Implementation strategy

1. **First slice — the two P1 stories**: Phases 1–4. After it, the chat answers the three questions and no wrong record is suggested. Stop and run the live checks for US1 and the automated half of SC-003.
2. **Second slice**: Phases 5–8 (physical first, what was read, looser searches, failed readings).
3. **Third slice**: Phases 9–11.

Commit per task or per small group; the suite is green at every commit.

## Story → task count

| Story | Tasks |
|---|---|
| Setup + foundation | T001–T010 (10) |
| US1 chat | T011–T019 (9) |
| US2 no contradiction | T020–T028 (9) |
| US3 physical first | T029–T031 (3) |
| US4 what was read | T032–T035 (4) |
| US4b looser searches | T036–T042 (7) |
| US5 failed reading | T043–T047 (5) |
| US6 guidance | T048–T049 (2) |
| US7 editions + session | T050–T054 (5) |
| Trace, eval, polish, validation | T055–T061 (7) |
| **Total** | **61** |
