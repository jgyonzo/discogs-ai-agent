# Tasks: Sectioned API and conversation-first collection app (030)

*Analysis pass applied 2026-12-07 (findings I1–I4, O1, C1–C3, U1–U4, A1, R1–R5): T087 added out of sequence in Phase 13.*

**Input**: Design documents from `/specs/030-sectioned-api-spa-shell/`
**Prerequisites**: plan.md, spec.md, research.md (R1–R17), data-model.md, contracts/, quickstart.md; UX: `docs/ux/collection_app_ux_brief_d2.md`, `docs/ux/screens/B01–B07`, `docs/ux/reference/prototype.dc.html`

**Tests**: REQUIRED (spec FR-052). Backend tests use the existing fakes (`tests/fixtures/`, `FakeDiscogsClient`, stub LLM) — no live calls. Frontend tests run without a backend (Vitest + MSW).

**Organization**: by user story. Path roots: `CA = collection-agent/src/collection_agent`, `CT = collection-agent/tests`, `CW = collection-web`.

**Standing rules for every task**
- Do NOT edit `CA/scan/**` or `CA/web/server.py`. Do NOT modify any pre-existing test file. After each backend phase run `cd collection-agent && pytest` — all 805 pre-existing tests must pass unmodified.
- The app calls only `/api/{platform,scan,chat,collection}/v1/…`. User-visible text only in `CW/src/platform/i18n/es.ts`. Interactive elements only via `CW/src/platform/ui/` primitives.
- Each guard test must be shown red on a seeded violation before it is committed (note it in the commit message).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: can run in parallel (different files, no dependency on an incomplete task)
- **[Story]**: US1–US11 from spec.md

---

## Phase 1: Setup

- [x] T001 Create the backend package skeleton: `CA/api/__init__.py`, `CA/api/{platform,scan,chat,collection}/__init__.py` (empty modules, docstrings citing plan.md and research R1)
- [x] T002 [P] Create `collection-agent/contracts/` with a `README.md` stating it holds published files other components may read (web-app.md §1), and add `catno-normalization.vectors.json` (≥ 12 input→normalized pairs derived from `CA/scan/search.py::normalize_catno`: separators ` -./_`, case, comma-joined multi-catno, empty)
- [x] T003 [P] Scaffold `collection-web/`: `package.json` (name `@discogs/collection-web`; scripts `dev`, `build`, `preview`, `typecheck`, `test`, `gen:api`, `check` = gen:api drift check + typecheck + test), `tsconfig.json`, `tsconfig.node.json`, `vite.config.ts` (`base: '/app/'`, dev proxy `/api` → env `COLLECTION_WEB_API_TARGET`, default `http://localhost:8022`), `tailwind.config.ts`, `postcss.config.js`, `index.html`, `src/main.tsx`, `src/App.tsx`, `src/index.css`, `.gitignore` (`node_modules`, `dist`), `README.md`; dependency versions aligned with `frontend/package.json` plus dev deps `openapi-typescript`, `vite-plugin-pwa`; run `npm install` and commit `package-lock.json`
- [x] T004 [P] Add Vitest setup in `CW/vitest.config.ts`, `CW/tests/setup.ts` (jest-dom, MSW server lifecycle) and an empty `CW/tests/msw/handlers.ts`
- [x] T005 Add the setting `web_app_dir` (`COLLECTION_AGENT_WEB_APP_DIR`, default `<repo>/collection-web/dist` resolved from the component root) in `CA/settings.py`, document it in `collection-agent/README.md`, and add `CT/unit/test_settings_web_app.py` (default path, env override, NOT in `PER_USER_FIELDS`)

---

## Phase 2: Foundational (blocks every user story)

### Backend composition

- [x] T006 Implement the error envelope helper and `ErrorEnvelope` pydantic model in `CA/api/errors.py` (same JSON shape as `scan/server.py::_error`)
- [x] T007 Implement `CA/api/legacy.py::legacy_endpoint(app, method, path)` returning the endpoint function already registered on the app for that method+path (raise a clear error if absent); unit test in `CT/unit/test_api_legacy_lookup.py`
- [x] T008 Implement `CA/api/platform/capabilities.py`: `SectionId`, `ALL_SECTIONS`, `CapabilityProvider`, default provider, and the FastAPI dependency factory `require_section(section_id, provider)` answering `403 section_disabled` via T006
- [x] T009 Implement `CA/api/platform/models.py` (`MeResponse`, `PlatformStatusResponse` per data-model §1.2) and `CA/api/platform/routes.py::mount_platform(app, …)` with `GET /api/platform/v1/me` (status route lands in US7)
- [x] T010 Implement `CA/api/compose.py::mount_sectioned_api(app, *, settings, store, scan_session, web_chat, sync_runner, username, scan_folder_id, discogs_client_factory, capabilities=None)` calling each section's `mount_*`; it must be the only module importing more than one section package
- [x] T011 Edit `CA/tenancy/context.py::UserContext.web_app()` to call `mount_sectioned_api(...)` on the app returned by the unchanged `create_web_app(...)`, passing `scan_folder_id` from the context's effective settings (so `api/` reads no per-user settings field); confirm `CT/unit/test_tenancy_guards.py` passes unmodified
- [x] T012 [P] Add guards in `CT/unit/test_api_guards.py`: (a) no `api/<section>` package imports another section package; (b) `scan/`, `web/`, `snapshot/`, `tools/`, `discogs/` never import `collection_agent.api`; (c) only `compose.py` imports several sections; (d) `api/` contains no read of a `PER_USER_FIELDS` attribute; (e) no source under `collection_agent/` references `collection-web/src`
- [x] T013 [P] Test `CT/unit/test_api_capabilities.py`: default provider enables all three; a provider dropping one section makes every route of that section answer `403 section_disabled` and `/me` omit it; platform routes are never gated

### Published description

- [x] T014 Implement `CA/api/openapi.py::sectioned_openapi(app)` (filter the app's OpenAPI to `/api/*/v1/` paths and the schemas they reference; stable key ordering) plus a `python -m collection_agent.api.openapi` exporter that builds a local-user app with inert placeholder collaborators (no token, no network, no LLM) and prints the JSON
- [x] T015 Add `CT/unit/test_api_openapi_snapshot.py`: regenerate and compare with `collection-agent/contracts/collection-api-v1.openapi.json`; failure message tells how to regenerate; generate and commit the file in THIS task (it then contains only the platform routes) and regenerate it in every later task that adds or changes a versioned route (T031, T032, T050, T057, T062, T063) so `pytest` stays green after each phase

### Serving the app

- [x] T016 Implement `CA/api/static.py::mount_web_app(app, web_app_dir)` per contracts/web-app.md §2 (mount at `/app/` only when `index.html` exists; SPA fallback; `no-cache` for `index.html`, manifest, service worker; immutable for hashed assets; never shadows `/` or `/api/`) and call it from `compose.py`
- [x] T017 [P] Test `CT/unit/test_api_static.py`: dir absent ⇒ `/app/` 404 and every legacy route unaffected; dir present ⇒ index served, deep link falls back to index, cache headers as contracted, `/` still the existing page
- [x] T018 Edit `CA/cli.py` serve banner: one extra line with the new app's address when built, or "new app not built — run `npm run build` in collection-web/" when not; extend with a NEW test `CT/unit/test_cli_serve_web_app_banner.py` (do not touch `test_characterization_serve_startup.py`; if its pinned banner would change, print the line after the pinned block and note it)

### Frontend platform layer

- [x] T019 Implement design tokens and touch primitives in `CW/src/platform/ui/`: `tokens.ts` (colors, radii, type scale from the B-screens, provisional), `Button.tsx`, `IconButton.tsx`, `Row.tsx`, `Card.tsx`, `Sheet.tsx` — every interactive primitive enforces min 44×44 px; tests in `CW/tests/components/ui.test.tsx`
- [x] T020 [P] Implement the text catalog `CW/src/platform/i18n/es.ts` (typed keys grouped by feature; seed with every text in brief §"Vocabulario y textos" and the screens B1–B7) and `t()` helper with interpolation and plural for "disco/discos"
- [x] T021 Implement the API client `CW/src/platform/api/client.ts` (typed `fetch` wrapper over generated `paths`; parses the error envelope into `ApiError { status, code }`; distinguishes network failure) and `errors.ts` (code → catalog key, unknown ⇒ generic). Until T067 generates the real schema, commit a hand-written minimal `schema.d.ts` marked TEMPORARY
- [x] T022 Implement `CW/src/platform/registry.ts` (`SectionDefinition` per data-model §2.2, `registerSections(me.sections, definitions)`) and `CW/src/platform/capabilities.tsx` (load `/me`, retryable error state, context provider)
- [x] T023 Implement the thread core in `CW/src/thread/`: `model.ts` (`ThreadItem`, `ComposerMode`, events per data-model §2.1), `reducer.ts` (root reducer delegating to registered section reducers; composer-mode rules table), `Thread.tsx` (renders items through registry `itemRenderers`, keeps newest content visible), `Composer.tsx` (text mode shell + registry `composerActions`), `Header.tsx` (title, avatar button, slot for collection status)
- [x] T024 [P] Implement `CW/src/account/Account.tsx` (screen behind the avatar; renders registry `accountBlocks`; back closes; mirrored to `history.pushState`) and the tiny overlay/history helper `CW/src/platform/overlay.ts`
- [x] T025 [P] Frontend structural guards in `CW/tests/guards/structure.test.ts`: features import only `platform/` (never another feature, never `thread/`/`account/`); `thread/` and `account/` import no feature; no import or file read leaves `collection-web/` except the two published files under `collection-agent/contracts/` (read only by `gen:api` and the vectors test); no string `/api/` without `/v1/`; no Discogs host or URL template; no secret-looking env usage
- [x] T026 [P] Frontend text guards in `CW/tests/guards/text.test.ts`: banned terms absent from catalog values (`snapshot`, `stale`, `no_match`, `release`, `pressing`, error-code patterns); no user-visible string literal in `.tsx` outside `platform/i18n`; no raw `<button`/`<a onClick` outside `platform/ui`; no `dangerouslySetInnerHTML`
- [x] T027 Wire `CW/src/App.tsx`: capabilities provider → registry → Thread/Account; greeting item on an empty thread; reducer tests for composer-mode rules in `CW/tests/reducer/core.test.ts`

**Checkpoint**: backend serves `/api/platform/v1/me` and (when built) the app shell at `/app/`; `npm run check` and `pytest` green.

---

## Phase 3: User Story 11 — The existing page keeps working, unchanged (P1)

**Goal**: prove, before any feature work, that mounting the sectioned API changes nothing that exists.
**Independent test**: pre-existing suite unmodified + equivalence harness green.

- [x] T028 [US11] Add `CT/integration/test_api_legacy_unchanged.py`: build the local-user app through `registry.local().web_app()`; assert every legacy route (022/026/028 list in research R2) is still registered with the same endpoint function identity as before mounting, `/` serves the existing page bytes, and the 029 byte-equality cycle still passes with the sectioned API mounted
- [x] T029 [US11] Add the reusable harness `CT/fixtures/sectioned.py`: twin apps (same scripted LLM + Discogs fakes, separate tmp data dirs) and a `drive_cycle(client, routes)` that runs the scripted full cycle (scan → add → duplicate refusal → chat turn → move plan → confirm → sync) through either the legacy or the v1 route map
- [x] T030 [US11] Add `CT/integration/test_api_two_views_one_state.py`: on ONE app, a scan started via legacy supersedes one in flight via v1 and vice-versa; a candidate registered via v1 can be added via legacy; a chat turn via v1 makes legacy answer `chat_busy`; a sync started via legacy is `sync_already_running` via v1 (SC-004, US11-2)

**Checkpoint**: unchanged-ness is pinned; later phases extend the harness.

---

## Phase 4: User Story 1 — Scan a record and add it with one tap (P1) 🎯 MVP

**Goal**: camera in the composer → match card → one-tap add, incl. duplicate handling.
**Independent test**: add one record not owned and one owned from the app; journal + fake Discogs agree.

### Backend

- [x] T031 [US1] Implement `CA/api/scan/routes.py::mount_scan(app, …)`: re-register the legacy endpoint functions for `scan`, `search`, `master-versions`, `add`, `session` under `/api/scan/v1/` with explicit `response_model`, `responses` (error envelope per status) and `require_section("scan")`
- [x] T032 [US1] Implement the gated skip in `CA/api/scan/routes.py` (research R4): issued-id check against `scan_session.session_id`/`seq`, `409 unknown_scan` + no journal line, otherwise delegate to the legacy skip function
- [x] T033 [P] [US1] Test `CT/integration/test_api_scan_v1.py`: each v1 scan route returns status+body identical to its legacy twin for the same scripted inputs (photo scan with/without candidates, manual search, master-versions incl. `unknown_master`/`superseded`, add incl. `needs_duplicate_confirmation` and allowlist rejection, session); skip: issued id journals once and is idempotent, unknown id ⇒ 409 and journal byte-unchanged, legacy skip still accepts the unknown id

### Frontend

- [x] T034 [P] [US1] Scan API bindings in `CW/src/features/scan/api.ts` (scan upload, search, masterVersions, add, skip, session) and MSW handlers + fixtures in `CW/tests/msw/scan.ts`
- [x] T035 [P] [US1] Implement `CW/src/features/scan/why.ts`: catno normalization mirroring the backend + `whySuggested(evidence, candidate)` returning catalog keys only when an evidence value backs them; test against `collection-agent/contracts/catno-normalization.vectors.json` in `CW/tests/features/why.test.ts`; add the twin backend test `CT/unit/test_catno_vectors.py`
- [x] T036 [US1] Scan reducer slice `CW/src/features/scan/reducer.ts`: photo chosen → `photo`+`progress`; result with candidates → `match`; add success/needs-duplicate/expired transitions; `MatchState` machine; a new scan aborts the in-flight identification request (`AbortController`) and a late or `superseded` result is discarded and never rendered (FR-023); tests in `CW/tests/reducer/scan.test.ts` (one test per row of the data-model §2.1 transitions table that concerns a single scan)
- [x] T037 [US1] Implement `CW/src/features/scan/MatchCard.tsx` per B02: "Creo que es esta edición:", cover/placeholder, title, year · country, format · label, why-line, duplicate chip ("Ya la tenés · N copia(s)") / unknown-ownership line, primary button "Agregar a mi colección" | "Agregar otra copia", secondary "Otras ediciones" (count only once known) and "No es este", "Ver en Discogs" from `release_page_url`; component tests incl. one-tap add sending `confirm_duplicate=true` ONLY when the card showed `in_collection`, and the second-tap path on `needs_duplicate_confirmation`
- [x] T038 [US1] Camera composer action in `CW/src/features/scan/CameraAction.tsx` (`<input type="file" accept="image/*" capture="environment">` behind the round camera button), the server's `413 image_too_large` refusal rendered with a catalog message (no client-side limit — the limit is server configuration), photo preview item (object URL, revoked on unmount), progress line "Leyendo la foto y buscando en Discogs…"
- [x] T039 [US1] Scan section definition `CW/src/features/scan/index.ts` (capability `scan`, renderers for `photo`/`progress`/`match`, composer action, reducer) and registration in `CW/src/App.tsx`; integration test `CW/tests/features/scan-add.test.tsx` covering US1 scenarios 1–5

**Checkpoint**: US1 works end to end against the real backend on the LAN.

---

## Phase 5: User Story 2 — Scan a stack of records in one session (P1)

**Goal**: session card + "Escanear el siguiente" / "Terminar".
**Independent test**: five scans, four adds, one left ⇒ one card "4 agregados · 1 salteado"; journal agrees.

- [x] T040 [US2] Extend `CW/src/features/scan/reducer.ts`: session opens on first add; adds stack as rows (with "copia extra"); unresolved match on "Escanear el siguiente" ⇒ skipped count +1 (server auto-close already journals it); unrecognized photo ⇒ `unrecognized` row; "Terminar" closes the card, skips an unresolved match via `skip`, emits thread event `scan/sessionFinished { scanIds }`; later scan opens a NEW card; open card always moves to the end of the thread; tests in `CW/tests/reducer/session.test.ts` (port every branch of the prototype's `add`/`scanNext`/`finish`/`skipMsgs`)
- [x] T041 [US2] Implement `CW/src/features/scan/SessionCard.tsx` per B04 (title "Sesión de escaneo"/"Sesión terminada", summary "N agregados · M salteados", rows with check, "Foto sin reconocer · Reintentar" row, embedded compact match with "Agregar" / "Otras" / "No es") and the session composer `SessionComposer.tsx` ("Escanear el siguiente" primary, "Terminar")
- [x] T042 [US2] Composer mode `session` in `CW/src/thread/Composer.tsx` (delegated to the scan section's composer contribution): the text field is not rendered and no chat message can be sent while a session is open (FR-024); test in `CW/tests/features/session.test.tsx` incl. thirty adds rendering one card (SC-010)
- [x] T043 [US2] `onResume` for scan in `CW/src/features/scan/index.ts`: after reload, read `scan/v1/session` and emit one finished session card with this server session's `added` outcomes (FR-019); test with MSW

---

## Phase 6: User Story 3 — "No es este": find the record another way (P1)

**Independent test**: from a wrong suggestion reach an outcome through each of the three options.

- [x] T044 [US3] Implement `CW/src/features/scan/HowToFind.tsx` per B06: "¿Cómo lo buscamos?" / "No pude reconocer este disco. ¿Cómo lo buscamos?" (reason from response structure: no candidates + no evidence kinds vs no candidates with evidence), options "Sacar otra foto" (primary, hint: contratapa, etiqueta, código de barras), "Escribir artista y título", "Dejar este disco para después"
- [x] T045 [US3] Reducer + composer `search` mode in `CW/src/features/scan/reducer.ts` and `CW/src/thread/Composer.tsx`: while a match or how-to-find is unresolved and no session is open, placeholder "O escribí artista y título…" and submit calls `scan/v1/search` (never chat); result renders as a `match`; "Dejar para después" calls skip and counts skipped in a session or appends a short agent line otherwise; tests in `CW/tests/reducer/howtofind.test.ts` and `CW/tests/features/howtofind.test.tsx` (US3 scenarios 1–4)

---

## Phase 7: User Story 5 — Ask and get answers with the records (P1)

**Goal**: chat in the thread with server-built rows and playlist cards.
**Independent test**: a listing question returns rows (title, year, folder, link); reply states the criterion.

### Backend

- [x] T046 [US5] Edit `CA/web/chat.py` additively: `WebChat.__init__(…, turn_observer=None)`, `run_turn(text, *, turn_reminder=None)` and `park_plan(plan) -> PendingPlanView` (non-blocking lock ⇒ `ChatBusyError`; expires any previous pending plan; writes no transcript entry; executes nothing); under the lock set `agent.format_reminder` to base + reminder for the turn and restore in `finally`; after a successful turn call `turn_observer(turn_messages, transcript_index)`; defaults byte-identical (existing `test_web_chat.py` unmodified); new tests in `CT/unit/test_web_chat_seams.py` (`park_plan` gate behavior; reminder is sent on every LLM request of the turn and never persisted; restored after success, failure and rewind; observer receives exactly this turn's messages)
- [x] T047 [P] [US5] Add `thumb_url: str | None = None` to `CollectionRecord` in `CA/models.py` and fill it in the instance pass of `CA/snapshot/sync.py` from `basic_information.thumb` (empty ⇒ None); tests in `CT/unit/test_snapshot_thumb.py` (pre-030 snapshot loads; field filled after a faked sync; zero extra requests; registry and tool payloads unchanged)
- [x] T048 [US5] Implement `CA/api/chat/models.py` (blocks incl. `folder_id` per row, `PendingPlanV1` with `target_folder_name` + `creates_folder`, `MessageResponseV1`, `HistoryResponseV1` per data-model §1.3) and `CA/api/chat/blocks.py::build_blocks(turn_messages, store, settings)` per research R6 (pair tool_calls↔tool results; last listing ⇒ records block; `playlist_links` ⇒ playlist block; drop rows whose instance is gone; never read assistant text)
- [x] T049 [US5] Implement `CA/api/chat/extras.py::ThreadExtras` (side table keyed by transcript index) and wire it as the `turn_observer` at composition (`compose.py` attaches it to the context's `WebChat`; adjust T011 call site to construct `WebChat` with the observer)
- [x] T050 [US5] Implement `CA/api/chat/routes.py::mount_chat`: `POST /messages` (calls `web_chat.run_turn(text, turn_reminder=STRUCTURED_REMINDER)`, same refusals/envelopes as legacy, returns reply + pending_plan + blocks), `GET /history` (legacy entries + blocks + plan_result), re-registered `plan/confirm` and `plan/cancel`; all with `require_section("chat")`
- [x] T051 [P] [US5] Tests `CT/unit/test_api_blocks.py` (verbatim-traceability audit over scripted turns: every id/link/count in a block equals a value in a tool payload or a snapshot field reached by a tool-supplied id — SC-006; no listing ⇒ `[]`; fallback_matches; truncated; playlist skipped) and `CT/integration/test_api_chat_v1.py` (busy, empty message, failed turn rewinds and stays usable, history carries blocks, legacy `/api/chat` reply for the same script is unchanged and legacy history has no new fields)

### Frontend

- [x] T052 [P] [US5] Chat API bindings `CW/src/features/chat/api.ts` and MSW handlers `CW/tests/msw/chat.ts`
- [x] T053 [US5] Chat reducer slice `CW/src/features/chat/reducer.ts`: send → `user` (`sending`) + `progress` "Pensando…"; reply → `agent` with blocks; `chat_busy` and failures → catalog errors; history → items (`onResume`); tests in `CW/tests/reducer/chat.test.ts`
- [x] T054 [US5] Implement `CW/src/features/chat/Bubble.tsx`, `RecordRows.tsx` (cover or neutral placeholder, title, "year · folder", whole row links to `release_url`, "N de T" when truncated; folder 1 shown as "Sin categoría"), `PlaylistCard.tsx` per B03 (name, "N discos · M videos", "Reproducir en YouTube", left-out note, one button per link when split) — text rendered as text
- [x] T055 [US5] Implement `CW/src/features/chat/Suggestions.tsx`: starting suggestions on the empty thread per B01 (incl. "Escanear un disco" dispatching a thread event the scan section handles — no import) and up to two follow-ups chosen by the answer's block kind (records ⇒ "Mover estos a una carpeta" / "Armar una playlist con estos", sent as ordinary messages; playlist or no block ⇒ none); chat section definition `CW/src/features/chat/index.ts`; integration test `CW/tests/features/chat.test.tsx` (US5 scenarios 1–7)

---

## Phase 8: User Story 6 — Move records, never without confirming (P1)

**Independent test**: request a move, cancel (fake Discogs unchanged), request again, confirm (moves executed; snapshot complete); and move just-scanned records without a sync.

### Backend

- [x] T056 [US6] Extract the live folder-resolution rules from `propose_moves` into a shared helper in `CA/tools/organize.py` (`resolve_target_folder(live_folders, name, create_if_missing)` returning target or a typed refusal) with `propose_moves` payloads byte-unchanged (existing organize tests unmodified)
- [x] T057 [US6] Implement `CA/api/chat/from_scans.py` + route `POST /api/chat/v1/plan/from-scans` per contracts/chat-api-v1.md §3: resolve `scan_ids` against `scan_session.log` (`added` only), build `WritePlan` (display from journaled title, `from_folder_id` = scan folder), park through `WebChat.park_plan` (no transcript entry), return `PendingPlanV1`, refusals `chat_busy` / `no_scans_resolved` / `folder_not_found` / `invalid_target_folder` / `discogs_error`
- [x] T058 [P] [US6] Test `CT/integration/test_api_plan_from_scans.py`: plan count = resolved adds; unknown/skipped ids in `not_found`; request cannot inject instance ids (extra fields ignored, pinned); confirm executes via unchanged `execute_plan` with live re-validation and succeeds for instances absent from the snapshot; snapshot live-write marker bumped; cancel/new-message/restart void it; folder rules; zero LLM calls

### Frontend

- [x] T059 [US6] Implement `CW/src/features/chat/PlanCard.tsx` per B03/prototype ("Mover N discos a «X»", "Todavía no se movió nada.", buttons "Mover N discos" / "Cancelar"; card leaves the tappable state at tap time), result item ("Moví N de M discos a «X»", list, failures with the app's own wording — known reason for "instance no longer in the collection", generic otherwise, never the server's raw `error` string) and cancelled item; title and button render from `target_folder_name` / `creates_folder` ("a una carpeta nueva «X»"), never from the legacy display string; reducer transitions for plan proposed / superseded by a new message / confirm / cancel / `plan_mismatch` / `no_pending_plan`
- [x] T060 [US6] Implement the move offer in `CW/src/features/chat/MoveOffer.tsx` + `FolderPicker.tsx`: chat reducer reacts to thread event `scan/sessionFinished` with "Sumaste N discos a «carpeta». ¿Querés moverlos a una carpeta?" and buttons "Elegir carpeta" / "Dejarlos donde están"; picker lists `collection/v1/folders` (minus the scan target) plus "Carpeta nueva"; choosing calls `plan/from-scans` and shows the standard plan card
- [x] T061 [US6] Tests `CW/tests/features/plan.test.tsx` and `CW/tests/reducer/plan.test.ts`: US6 scenarios 1–6 and brief journey 6 (session → offer → folder → plan with real count → nothing sent until confirm)

---

## Phase 9: User Story 7 — State of the collection, sync, Account (P1)

**Independent test**: after an add the header shows pending additions; sync from Account; header returns to "al día".

### Backend

- [x] T062 [US7] Implement `GET /api/platform/v1/status` in `CA/api/platform/routes.py` + `CA/api/platform/status.py` (state mapping table of data-model §1.2; `pending_adds` via session-log vs snapshot `instance_id` reconciliation, `null` when not countable; `record_count`; zero Discogs requests)
- [x] T063 [US7] Implement `CA/api/collection/routes.py::mount_collection`: re-register `status` and `sync`; new `GET /folders` (`FoldersResponse`, live `get_folders` through the context's client factory, folder 0 omitted, `is_scan_target`), `require_section("collection")`
- [x] T064 [P] [US7] Tests `CT/unit/test_api_platform_status.py` (every row of the mapping table; countable vs null; add absorbed by a same-process sync is not counted) and `CT/integration/test_api_collection_v1.py` (status/sync identical to legacy incl. 409; folders shape, live failure ⇒ 502)

### Frontend

- [x] T065 [US7] Implement `CW/src/platform/status.ts` (poll `/api/platform/v1/status`: ~2 s while `sync.state == running`, on focus, and after every add, plan confirm, sync request and chat reply — a sync started by asking in the thread shows in the header at once) and `CW/src/features/collection/headerText.ts` (pure mapping per data-model §2.3) with exhaustive tests `CW/tests/features/headerText.test.ts`
- [x] T066 [US7] Implement the collection section `CW/src/features/collection/`: header status contribution (dot + text), `SyncLine.tsx` thread lines ("La sincronización se cortó en X de Y · Retomar", changed-during-sync, missing ⇒ card "Sincronizar"), `AccountBlock.tsx` per B07 limited to D2 ("Conectada como <usuario>", state, "Sincronizar", "Carpeta para lo que escaneo" read-only by name, "Ver mi colección en Discogs" from `collection_url`) — no usage/sign-in/delete rows; `index.ts`; tests `CW/tests/features/collection.test.tsx` (US7 scenarios 1–8 incl. `sync_already_running`)
- [x] T067 Generate and commit `collection-agent/contracts/collection-api-v1.openapi.json` (exporter of T014), implement `npm run gen:api` (`openapi-typescript` → `CW/src/platform/api/schema.d.ts`), replace the TEMPORARY schema, fix all type errors, and make `npm run check` fail on drift (regenerate + `git diff --exit-code` equivalent in a script `CW/scripts/check-schema.mjs`)
- [x] T068 [US11] Extend the equivalence harness: `CT/integration/test_api_equivalence.py` runs the scripted full cycle through legacy routes on app A and v1 routes on its twin B and asserts identical Discogs writes, journal lines (modulo session id/timestamps via injected clock), patched snapshot, and that every field of each legacy response appears unchanged in the v1 response (SC-005)
- [x] T069 [US10] Extend the 029 two-user suite for v1: `CT/integration/test_api_two_users.py` reuses `tests/fixtures/tenancy.py` to drive the full v1 cycle for two users with colliding session/scan ids; zero cross-user reads/writes incl. plan-from-scans and blocks (SC-011)

**Checkpoint**: all P1 stories complete — the app does everything the existing page does.

---

## Phase 10: User Story 4 — Choose a different edition (P2)

- [x] T070 [US4] Implement `CW/src/features/scan/EditionsSheet.tsx` per B05: opens over the thread; lists the scan's alternative candidates and, on open, the `master-versions` result; each row = thumbnail + only what differs from the suggestion (year, country, label, format), "coincide con tu foto" marks from `why.ts`, selection ring, link to the edition on Discogs (no detail control); "mostrando N de T" from `total_versions`; honest empty messages for all-already-shown vs none-found; footer button "Agregar esta edición" | "Agregar otra copia"
- [x] T071 [US4] Reducer transitions for the sheet (open/select/add/close, `unknown_master`/`superseded` ⇒ expired state, Discogs failure ⇒ retryable error keeping the card usable) and the count on "Otras ediciones (N)" once known; tests `CW/tests/features/editions.test.tsx` (US4 scenarios 1–4) and `CW/tests/reducer/editions.test.ts`

## Phase 11: User Story 8 — Every error says what happened and what to do (P2)

- [x] T072 [US8] Unsent messages in `CW/src/features/chat/reducer.ts` + `Bubble.tsx`: network failure ⇒ message dimmed, "No se envió: sin conexión", "Reintentar" on the same message re-sends the same text once; never duplicates on success
- [x] T073 [US8] Complete the error catalog in `CW/src/platform/api/errors.ts` + `es.ts` for every code in the four contracts (`chat_busy`, `chat_error`, `superseded`, `unknown_master`, `unknown_scan`, `journal_error`, `sync_already_running`, `no_pending_plan`, `plan_mismatch`, `folder_not_found`, `invalid_target_folder`, `no_scans_resolved`, `discogs_error`, `section_disabled`, vision/upload errors, size limit) — each with what happened + what to do; a guard test `CW/tests/guards/errors.test.ts` asserts every code in the OpenAPI file has a catalog entry and no entry contains its code
- [x] T074 [US8] Scan failure paths: identification/Discogs error keeps an open session and offers retry or name search; section chunk load failure shows a retryable "esta parte no está disponible"; tests `CW/tests/features/errors.test.tsx` (US8 scenarios 1–5)

## Phase 12: User Story 9 — Home screen (P2)

- [x] T075 [US9] Configure `vite-plugin-pwa` in `CW/vite.config.ts` per research R14 (`generateSW`, precache shell only, `navigateFallback: '/app/index.html'`, deny `/api/`, no runtime caching, `registerType: 'prompt'`), manifest (name, short_name, `start_url`/`scope` `/app/`, standalone, theme colors from tokens), icons in `CW/public/`, Apple meta tags in `CW/index.html`
- [x] T076 [US9] Shell states in `CW/src/App.tsx` + `CW/src/platform/shell.tsx`: "No puedo conectarme con el servidor" (retry; no collection data rendered), "Hay una versión nueva · Recargar", failed-chunk ⇒ "Recargá para actualizar"; service-worker registration guarded so the app is fully functional when registration is unavailable; tests `CW/tests/features/shell.test.tsx`; build-output guard `CW/tests/guards/build.test.ts` (generated worker config has no `/api/` caching route; no secret-like strings in `dist/` when present)

## Phase 13: User Story 10 — Sections independent, enabled per user (P2)

- [x] T077 [US10] Backend versioning proof `CT/integration/test_api_section_versioning.py`: mount a throwaway `scan/v2` router in the test; all `scan/v1`, chat and collection responses for the scripted cycle are unchanged (spec US10 scenario 1)
- [x] T078 [US10] Lazy section loading in `CW/src/platform/registry.ts` + `CW/src/App.tsx` (each feature behind `import()`; a failed load affects only that section) and capability tests `CW/tests/features/capabilities.test.tsx`: with `sections` lacking `scan` the camera, scan suggestions and scan renderers are absent and the thread works; lacking `collection` the header shows no status and Account has no collection block (SC-009)
- [x] T087 [US10] Room for later designs (FR-045): add to `CW/src/platform/` a `gate` slot (a screen the shell shows instead of the thread when the platform says so), a `platformItems` channel (thread cards placed by the platform, not by a section) and an avatar `indicator` prop — all unused in D2; prove them in `CW/tests/features/extension-points.test.tsx` with test-only fixtures (a fake "esperando aprobación" gate, a fake platform card, an avatar dot) without importing or editing any feature

---

## Phase 14: Polish & governance

- [x] T079 [P] Amend `docs/collection_agent_distribution_roadmap.md` §3.8 and the D2 definition (functional parity, no tabs, registry role = what each section contributes to the thread) with a dated note pointing at this spec (FR-048)
- [x] T080 [P] Amend `.specify/memory/constitution.md` Principle VI: add `collection-web` to the component list (v1.2.1 → v1.2.2, PATCH, sync-impact report updated); update the component descriptions in `README.md`
- [x] T081 [P] Write `collection-web/README.md` (run, build, check, structure, how to add a section, the contract files it reads) and add a "Sectioned API + new app" section to `collection-agent/README.md`
- [x] T082 Parity audit: produce `specs/030-sectioned-api-spa-shell/parity-audit.md` — a table of every capability in 022 `scan-api.md` (+amendments) and 028 `web-ui-api.md` vs where it is reachable in the new app, and every new-app capability vs the existing page (expected extras: only the brief's stated differences) (spec FR-004, assumption "Functional parity, with stated differences")
- [x] T083 Accessibility and touch pass on the built app at 390×844 and with the keyboard open: composer/session buttons pinned to the visual viewport, focus order, labels on icon buttons, contrast of provisional tokens; fix findings in `CW/src/platform/ui/` and `CW/src/thread/`
- [x] T084 Full gates: `cd collection-agent && pytest` (805 pre-existing unmodified + new; record the new total), `cd collection-web && npm run check && npm run build`; confirm `git diff main -- collection-agent/src/collection_agent/scan collection-agent/src/collection_agent/web/server.py` is empty and no pre-existing test file changed (`git diff main --stat -- collection-agent/tests` shows only added files)
- [x] T085 Update `CLAUDE.md` with the merged-state block for 030 on the feature branch (single-PR flow) and remove the "in flight" pointer wording accordingly
- [x] T086 OWNER-ONLY: run the live-validation checklist in `specs/030-sectioned-api-spa-shell/quickstart.md` on the phone and record results there (ten journeys, safety checks, transversals, home screen as far as plain HTTP allows, existing page, container) — CLOSED 2026-12-08: ten journeys, safety, transversals and home screen validated by the owner (notes per check in quickstart.md); existing page + container WAIVED by the owner; "no local copy" (optional) not run

---

**Implementation notes (2026-12-07).** T001–T085 and T087 done; T086 closed by the
owner on 2026-12-08 (existing-page checks waived). Totals: backend 940 tests (805 pre-existing unmodified + 135 new),
app 207 tests. Deviations from the task text are listed in
`parity-audit.md` §3 (startup notice on stderr, in-session unrecognized
photo, move-offer wording, 404 for a missing built file, test-file layout,
T083 not checked on a real screen).

---

## Dependencies & execution order

- Phase 1 → Phase 2 → Phase 3 (US11 pins) → P1 stories → P2 stories → Polish.
- Within the P1 stories: US1 → US2 → US3 (same scan reducer and card); US5 is independent of US1–US3 after Phase 2; US6 needs US5 (chat section) and US2 (session-finished event) for the move offer, but T056–T059 need only US5; US7 is independent after Phase 2. T067 needs all backend routes (T031–T032, T050, T057, T062–T063).
- P2: US4 needs US1; US8 needs US5 + US1; US9 and US10 need only Phase 2 (+ T067 for T073's guard).
- Backend tasks never depend on frontend tasks. A backend-only checkpoint (T001–T018, T028–T033, T046–T051, T056–T058, T062–T064, T068–T069, T077) is shippable and fully tested on its own.

## Parallel opportunities

- Phase 1: T002, T003, T004 in parallel.
- Phase 2: backend (T006–T018) and frontend (T019–T027) tracks in parallel; within them T012/T013/T017 and T020/T024/T025/T026.
- After Phase 3: one person on scan (US1→US2→US3→US4), one on chat (US5→US6→US8), one on collection/status (US7→US9).
- Tests marked [P] sit in their own files.

## Implementation strategy

1. **MVP** = Phases 1–4: the thread with one-tap scan-and-add from the phone, on the sectioned API, with the existing page pinned unchanged.
2. Add US2 + US3 → the complete scan flow of the design.
3. Add US5 + US6 → chat with rows and guarded moves, incl. moving what was just scanned.
4. Add US7 (+ T067–T069) → all P1 done; functional parity reached; publish the OpenAPI file.
5. P2 stories in any order; then polish, governance docs and the owner's live validation (T086) before merge.

## Story → task count

| Story | Tasks |
|---|---|
| Setup / Foundational | 27 (T001–T027) |
| US11 existing page unchanged | 4 (T028–T030, T068) |
| US1 scan + one-tap add | 9 (T031–T039) |
| US2 scan session | 4 (T040–T043) |
| US3 "No es este" | 2 (T044–T045) |
| US5 ask + structured answers | 10 (T046–T055) |
| US6 moves | 6 (T056–T061) |
| US7 status, sync, Account | 5 (T062–T066) + T067 |
| US4 editions | 2 (T070–T071) |
| US8 errors | 3 (T072–T074) |
| US9 home screen | 2 (T075–T076) |
| US10 sections / capabilities | 4 (T069, T077–T078, T087) |
| Polish & governance | 8 (T079–T086) |
