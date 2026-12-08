# Research: Sectioned API and conversation-first collection app (030)

Decisions taken while planning, each with its rationale and the alternatives
rejected. Code references are to `collection-agent/src/collection_agent/` as
of `main` at 5726c7c.

## R1 — How the sectioned API composes with the existing app and with 029

**Decision**: A new package `collection_agent/api/` with one sub-package per
section (`api/scan/`, `api/chat/`, `api/collection/`) plus `api/platform/` and
a composition module `api/compose.py::mount_sectioned_api(app, ...)`. It is
called by `tenancy/context.py::UserContext.web_app()` right after the
unchanged `create_web_app(...)`, on the same app object. For every capability
that exists today, the section router **registers the existing endpoint
function again under the versioned path** (`app.add_api_route(new_path,
endpoint=<the function already registered for the legacy path>, ...)`),
looked up from `app.routes` by legacy path and method.

**Rationale**:
- The scan handlers are closures over per-app state (`cycles`,
  `generation`, `state_lock` in `scan/server.py::create_app`). Re-registering
  the same function object is the only way to share that state without
  editing `scan/server.py`; the versioned route and the legacy route are then
  the same code on the same state, so FR-004 (same outcomes, same refusals,
  same gates, same fields) holds by construction and FR-047's "two views of
  one state" is free.
- It composes with 029 R1 ("one app instance per user context") instead of
  fighting it: the sectioned API is part of each context's app, so 029's
  isolation and its selector guard
  (`test_no_route_of_a_users_app_takes_a_user_selector`) cover the new
  routes automatically (FR-011).
- This answers the roadmap's open question 7 concern ("harder to version by
  section"): versioning lives in the route table, not in the handlers. A
  `v2` of one section is a new router registering new functions next to
  `v1`; nothing else moves (pinned by a test, US10 scenario 1).
- `scan/server.py` diff stays zero (the 028/029 tradition). `web/server.py`
  diff stays zero.

**Alternatives considered**: *ASGI path-rewriting middleware* — rejected: the
versioned routes would be invisible to the OpenAPI description (FR-012) and
to the selector guard. *Extract the handlers out of the closure into
per-user engine objects* (roadmap Q7's "durable design") — rejected for this
feature: it rewrites the most-tested file for no behavior gain, and breaks
the unmodified-tests rule; it remains possible later behind the same routes.
*In-process HTTP forwarding (TestClient/httpx to the legacy path)* —
rejected: double serialization, multipart re-encoding for photo uploads, and
a second request lifecycle for nothing.

## R2 — Versioned paths

**Decision**: Keep the legacy leaf names under each section's version
prefix, so the mapping is mechanical and auditable:

| Legacy | Sectioned v1 |
|---|---|
| `POST /api/scan` | `POST /api/scan/v1/scan` |
| `GET /api/search` | `GET /api/scan/v1/search` |
| `GET /api/master-versions` | `GET /api/scan/v1/master-versions` |
| `POST /api/add` | `POST /api/scan/v1/add` |
| `POST /api/skip` | `POST /api/scan/v1/skip` (gated — R4) |
| `GET /api/session` | `GET /api/scan/v1/session` |
| `POST /api/chat` | `POST /api/chat/v1/messages` (structured — R6) |
| `GET /api/chat/history` | `GET /api/chat/v1/history` (+ blocks) |
| `POST /api/chat/plan/confirm` | `POST /api/chat/v1/plan/confirm` |
| `POST /api/chat/plan/cancel` | `POST /api/chat/v1/plan/cancel` |
| — | `POST /api/chat/v1/plan/from-scans` (new — R7) |
| `GET /api/collection/status` | `GET /api/collection/v1/status` |
| `POST /api/sync` | `POST /api/collection/v1/sync` |
| — | `GET /api/collection/v1/folders` (new — R7) |
| `GET /api/health` | covered by `GET /api/platform/v1/status` |
| — | `GET /api/platform/v1/me`, `GET /api/platform/v1/status` |

**Rationale**: the owner's decision was "same responses, only the addresses
change"; renaming leaves too would add a translation table with no benefit.
`/api/<section>/v1/` cannot collide with any legacy path (`/api/chat/...`
legacy leaves are `history` and `plan/*`; `v1` is a new segment).

**Alternatives considered**: REST-style resource names (`/scans`,
`/scans/{id}/skip`) — rejected for v1: it is a redesign; available as a
section's v2.

## R3 — Capability enforcement (FR-010, US10)

**Decision**: `api/platform/capabilities.py` defines a `CapabilityProvider`
callable returning the set of enabled section ids for the app's user.
`mount_sectioned_api` receives it (default: all three). Every versioned
route of a section is registered with a FastAPI dependency
`require_section("<id>")` that returns the standard error envelope with
`403 section_disabled` when the section is not in the set. `GET
/api/platform/v1/me` reports the same set. Legacy routes are not gated
(unchanged behavior, FR-047); hosted mode will not mount them (roadmap
§3.3).

**Rationale**: one provider feeds both the report and the enforcement, so
they cannot disagree. Local mode needs no setting (FR-051): the default
provider is "all". Tests inject a provider that drops one section (SC-009).
D3 replaces the provider with a per-user one — no route changes.

**Alternatives considered**: a `Settings` knob listing enabled sections —
rejected: it would be a per-user value in deployment configuration (029's
separation) and nothing in local mode needs it.

## R4 — The gated skip (FR-006)

**Decision**: `api/scan` registers its own thin `skip` function: it checks
that `scan_id` was issued by this session — `scan_id == f"{session_id}-{n}"`
with `1 <= n <= scan_session.seq` — returns `409 unknown_scan` and journals
nothing otherwise, and calls the legacy skip function for an issued id.

**Rationale**: `ScanSession.next_scan_id()` is the only issuer and its ids
are `"{session_id}-{seq}"`, so "issued" is decidable from the session object
the composition already holds, with no access to the closure's private
`cycles`. For issued ids the legacy function runs unchanged (idempotence
included). The legacy endpoint keeps the recorded 029 finding (b).

## R5 — The published API description and type generation (FR-012, FR-042)

**Decision**: The versioned routes are registered with explicit
`response_model=` (the existing pydantic models: `ScanResponse`,
`VersionsResponse`, `AddResponse`, `SessionResponse`, `ChatResponse`-derived,
`HistoryResponse`-derived, `PlanConfirmResponse`,
`CollectionStatusResponse`-derived) and `responses=` declaring the error
envelope per status. A function `api/openapi.py::sectioned_openapi(app)`
filters the app's OpenAPI document to the `/api/*/v1/` paths and their
schemas. The result is committed at
`collection-agent/contracts/collection-api-v1.openapi.json`; a unit test
regenerates it and fails on any difference (same "snapshot of a contract"
discipline as the docker-packaging guard). `collection-web` generates
`src/platform/api/schema.d.ts` from that file with `openapi-typescript`
(dev dependency), commits it, and its `check` script regenerates and fails
on drift; `tsc` then fails wherever the app uses a field that changed.

**Rationale**: the contract file is the only thing that crosses the
component boundary (Principle VI: components couple only through documented
contracts). The frontend build needs no running backend and no Python. Drift
is caught twice: backend test (schema vs code) and frontend check (types vs
schema).

**Alternatives considered**: generating types from a running server's
`/openapi.json` — rejected: build depends on a live process. Hand-written
TypeScript types — rejected: the exact failure FR-042 exists to prevent.
`openapi-fetch` runtime client — rejected: a thin hand-written `fetch`
wrapper typed by the generated `paths` is ~60 lines and one fewer runtime
dependency.

## R6 — Structured answers (FR-029 to FR-031; brief pending "who builds the blocks")

**Decision**: The **server** builds the blocks, deterministically, from the
tool results of the turn. Never the language model.

- `web/chat.py::WebChat` gains three additive, default-off seams (the only
  edit under `web/`; the third, `park_plan`, is used by R7): `run_turn(text, *, turn_reminder=None)` — a transient
  instruction set on `agent.format_reminder` for the duration of the turn,
  under the chat lock, restored in `finally`; and an optional constructor
  argument `turn_observer` called under the lock with the turn's slice of
  `session.messages` and the transcript index of the assistant entry.
  Defaults reproduce today's behavior byte for byte (existing chat tests
  pass unmodified).
- `api/chat/blocks.py::build_blocks(turn_messages, store, settings)` pairs
  each `tool_calls` entry with its `tool` result and emits:
  - a **records block** from the *last* listing result of the turn
    (`filter_records.matches` / `fallback_matches`, `top_n` entries): for
    each entry it takes `instance_id` and `release_url` verbatim from the
    tool payload and reads title, artists, year, folder name and `thumb_url`
    (R9) from the snapshot record with that `instance_id`; plus `count` and
    `truncated` verbatim from the payload.
  - a **playlist block** from a `playlist_links` result: links and labels
    verbatim, record/video counts, and `skipped_records` verbatim.
- Blocks are kept in a side table keyed by transcript index
  (`ThreadExtras`), not on `ChatEntry`, so the legacy history response is
  unchanged. `GET /api/chat/v1/history` returns the legacy entries with an
  additive `blocks` field; `POST /api/chat/v1/messages` returns `reply`,
  `pending_plan` and additive `blocks`.
- Turns sent through the sectioned endpoint carry a transient reminder
  (`STRUCTURED_REMINDER`): the app shows the records itself, so state the
  criterion and the count in one or two sentences and do not enumerate them.
  Same pattern and same reason as 028 addendum 3 for move plans. Turns sent
  through the legacy endpoint carry no such reminder and are unchanged.

**Rationale**: this is the 019 discipline (identifiers and links come from
tools, never from the model) applied to a new surface, and makes SC-006
checkable: every id, link and count in a block is copied from a tool payload
or looked up by an id from one. Building from the turn's own tool results —
not from `session.last_listing_instance_ids` — keeps a turn that listed
nothing from showing a stale list.

**Known limit, accepted**: the rows are the tool's listing, not the model's
reading of it. If the model narrows a 25-row listing to "these 3" in prose,
the block still shows the listing. The reminder steers the model to describe
the listing rather than re-filter it; the block states its own count. A
cross-view effect is also accepted: a turn sent from the new app shows in
the legacy page's transcript as its short text, without rows.

**Alternatives considered**: *the model emits the blocks as JSON* —
rejected: model-authored ids/links (the 018 incident class). *A new
"render" tool the model calls* — rejected: same authorship problem plus an
extra round per answer. *Thread-local recorder wrapping tool functions* (no
edit under `web/`) — rejected: hidden control flow to avoid a five-line
explicit seam.

## R7 — Moving the records just scanned (FR-027)

**Decision**: `POST /api/chat/v1/plan/from-scans` with body
`{scan_ids: [...], target_folder_name: str, create_if_missing: bool}`. The
server resolves each `scan_id` against **its own** `ScanSession.log`
(outcome `added`, with the `instance_id`, `release_id` and `release_title`
it journaled), builds a `WritePlan` — `from_folder_id` = the scan folder the
adds went to — parks it on `AgentSession.pending_plan` under the chat lock
(through `WebChat.park_plan`, an additive method — the lock is private)
exactly like `propose_moves` does (expiring any previous plan), and returns
the standard `pending_plan` view. Confirm/cancel are the existing gate
(`plan/confirm`, `plan/cancel`) and the existing `execute_plan`, unchanged.
Ids that are not `added` outcomes of this session are reported in
`not_found` and never planned. Folder resolution reuses the same live rules
as `propose_moves` (case-folded match against live folders; folder 0
refused; unknown name ⇒ `404 folder_not_found` with the live names unless
`create_if_missing`), factored into a shared helper in `tools/organize.py`
without changing `propose_moves`' behavior.

To choose the destination the app needs the folder names:
`GET /api/collection/v1/folders` returns the live folder list (one
already-contracted Discogs read, `get_folders`) with the scan folder
flagged. The same response serves Account's read-only "Carpeta para lo que
escaneo" (FR-036).

**Rationale**:
- `execute_plan` already re-validates every instance live and never trusts
  the snapshot for writes, so a plan built from the session log executes
  correctly even though those instances are not in the snapshot.
  `patch_moved_instances` skips instances it does not know and still bumps
  the live-write marker — the next sync picks the records up in their new
  folder.
- The request carries references (scan ids) and a folder name — the same
  kind of input the model gives `propose_moves` — never instance ids, so the
  "no request body can supply the content of a write" gate holds (FR-007).
- It lives in the Chat section because a move plan is a chat-section object
  with one pending slot per user. The router receives the `ScanSession`
  (a core object) by injection and does not import `api/scan` (FR-003).

**Alternatives considered**: *teach the model a "recent adds" source for
`propose_moves`* — rejected for D2: changes the agent's tools and prompt for
a flow the design drives with buttons. *Sync first, then ask the model* —
rejected by the owner (clarification 2026-12-07). *Complete records in the
snapshot at add time* — recorded as a separate later feature.

## R8 — Platform status and "N sin sincronizar" (FR-009, FR-032, FR-033)

**Decision**: `GET /api/platform/v1/status` returns one small object the
header polls:

- `collection`: `state` (`current` | `pending_changes` | `incomplete` |
  `changed_during_sync` | `missing`), `record_count`, `synced_at`,
  `pending_adds` (int or null);
- `sync`: the existing `SyncStatusView` verbatim.

`state` is a mapping of facts the backend already has: snapshot absent ⇒
`missing`; completeness `partial` ⇒ `incomplete`; completeness `stale` ⇒
`pending_changes`, or `changed_during_sync` when the last sync run ended in
the `stale` terminal state; `complete` ⇒ `current`. `pending_adds` = the
number of `added` outcomes in this session's log whose `instance_id` is not
a snapshot record (the 028 addendum-5 reconciliation, reused); `null` when
the snapshot is stale for a reason this session cannot count (a restart
since the adds, or a write from elsewhere). `record_count` =
`instance_count` + `pending_adds` (when known).

`GET /api/collection/v1/status` stays the legacy response verbatim.

**Rationale**: sections must not consult each other, and both the header and
the chat need this. The mapping to user-language states is done once, on the
server, so no client ever sees `stale`. The count is honest by construction:
unknown is `null` and the app says "hay cambios sin sincronizar" without a
number (FR-033).

## R9 — Cover images in answers (spec assumption "Cover images in answers")

**Decision**: Add one optional field `thumb_url: str | None = None` to
`CollectionRecord`, filled by the sync's **instance pass** from
`basic_information.thumb` — data already present in the collection-listing
responses the sync fetches on every run. Zero extra Discogs requests, no
enrichment change. Existing snapshots stay readable (the field defaults to
`None`); covers appear after the next standard sync. Rows without a
thumbnail show the neutral placeholder.

**Rationale**: journey 8 of the brief asks for rows "con tapa"; without this
every row is a placeholder forever. The listing already carries the URL, the
instance pass already rebuilds every record on every sync, and scan
candidates already hot-link the same kind of URL (`Candidate.thumb_url`).
Only the URL is stored — no image bytes (023's licensing containment is
about downloaded images and is not touched).

**Cost, flagged for the owner**: this is the one place the plan goes beyond
the spec as written — FR-050 said the sync and the snapshot format do not
change. The spec is amended (FR-050, FR-005) to allow exactly this additive
optional field, and 017's snapshot-schema contract gets its second
amendment. If the owner prefers not to touch the sync in D2, the fallback is
"placeholder only" with no other change to the plan.

**Alternatives considered**: *fetch a cover per row on demand* — rejected:
one Discogs request per row against the shared 60/min budget. *Use the
enrichment pass* — rejected: unnecessary, the listing has it.

## R10 — Serving the new app (FR-042, FR-043, FR-047)

**Decision**: `mount_sectioned_api` mounts the built app at `/app/` from the
directory named by a new deployment setting
`COLLECTION_AGENT_WEB_APP_DIR` (default: `<repo>/collection-web/dist`,
resolved from the component root like the other path defaults). If the
directory has no `index.html`, nothing is mounted, `GET /app` answers `404`,
and the `serve` banner prints one line saying the new app is not built. The
mount is a small static handler with SPA fallback (unknown paths under
`/app/` return `index.html`; hashed assets get long cache headers;
`index.html`, the manifest and the service worker are `no-cache`). The
legacy page keeps `/`. Development: `npm run dev` in `collection-web/` with
the Vite proxy sending `/api` to the backend named by the dev-only
environment variable `COLLECTION_WEB_API_TARGET` (default
`http://localhost:8022`).

**Rationale**: same origin ⇒ no CORS and nothing to configure on a phone.
A distinct prefix keeps the legacy page and its guard-tested static path
untouched. The backend reads only a build output directory named by
configuration — no import, no source dependency (Principle VI). The
container image does not contain `collection-web/`, so in the container the
mount is simply absent (owner decision: packaging is D4) and the 027
packaging guards pass unmodified.

**Alternatives considered**: serving the app at `/` and moving the legacy
page — rejected: breaks FR-047 and 028's page guards. A separate static
server/port — rejected: second origin, CORS, two addresses on the phone.

## R11 — Front-end stack and structure

**Decision**: React 18 + Vite 5 + TypeScript 5 + Tailwind 3 (the roadmap's
decision; the same versions as the existing `frontend/` component, with
which no code is shared). Vitest + Testing Library + jsdom + MSW for tests.
`lucide-react` for icons, `clsx`. No router library, no state library, no
data-fetching library.

```text
collection-web/src/
  platform/      api client + generated types, i18n catalog, design tokens,
                 touch primitives, capability context, status polling,
                 section registry
  thread/        the thread: item model, reducer (state machine), composer,
                 header, renderer that asks the registry how to draw an item
  features/
    scan/        match card, session card, editions sheet, "¿Cómo lo
                 buscamos?", scan API bindings, scan part of the reducer
    chat/        message bubbles, record rows, playlist card, plan card,
                 suggestions, chat API bindings
    collection/  header status wording, sync line, Account's collection
                 block, collection API bindings
  account/       the Account screen (shell; sections contribute blocks)
```

- **Section registry** (FR-044): each feature exports one
  `SectionDefinition { id, capability, itemRenderers, composerActions,
  accountBlocks, reducer, onResume }`. The thread and Account draw only what
  the registry holds; a section whose capability is not enabled is not
  registered. This is the registry's role when there is no navigation:
  it declares **what each section contributes to the thread**, and it is the
  one place gating happens.
- **Features do not import each other**, and `thread/` and `account/` import
  features only through the registry. Enforced by a Vitest structural test
  that scans import specifiers (the same style as the Python guards; no
  lint-plugin dependency).
- **Cross-section flows go through thread events**, not imports: finishing a
  scan session dispatches `scan/sessionFinished { scanIds }`; the chat
  feature's reducer reacts by showing the move offer. Neither imports the
  other.
- **The thread is a pure reducer** over `ThreadItem[]` + composer mode
  (`text` | `search` | `session`), ported from the prototype's `Component`
  state machine. Pure ⇒ testable without a browser or a backend.
- **No screen router**: two screens (thread, Account) and two overlays
  (editions sheet, folder picker) held in state and mirrored to
  `history.pushState` so the phone's back gesture closes them.

**Rationale**: minimal dependencies is the repo's culture; each rejected
library would be used for a few dozen lines.

## R12 — Interface language, vocabulary and server-authored text (FR-037, FR-038)

**Decision**: All interface text lives in `platform/i18n/es.ts` (one typed
catalog, keys by feature). The app **never displays a server `message`
string**: errors are rendered from the error `code` through the catalog
(unknown code ⇒ a generic "Algo salió mal" with retry), scan outcomes from
the response's own structure (no candidates and no evidence kinds ⇒ not
recognized; no candidates with evidence ⇒ nothing found on Discogs), plan
results from the structured `moves`. The only server-authored
prose shown is the agent's `reply`, which follows the language of the
question. A Vitest guard fails if a banned term (`snapshot`, `stale`,
`no_match`, `release`, `pressing`, `sync` as an English word, raw error
codes) appears in a catalog value, and another fails on user-visible string
literals in components outside the catalog.

**Rationale**: the server's messages are English and written for the legacy
page; translating on the server would change legacy responses. Codes are
already stable contract values.

## R13 — "Why this edition" and one-tap duplicate (FR-017, FR-018)

**Decision**: Client-side, as the brief specifies.
- *Why*: compare `evidence_summary` (what the photo let the pipeline read)
  with the candidate's `catno` and `label`, using a normalization that
  mirrors `scan/search.py::normalize_catno` (strip ` -./_`, case-fold). A
  shared fixture file of normalization vectors is checked by a test on each
  side so the two cannot drift silently. No claim is shown without an
  evidence value behind it.
- *Duplicate*: when the candidate's duplicate state says the record is in
  the collection (with its count), the button reads "Agregar otra copia" and
  the request carries `confirm_duplicate=true`. When the state is not-owned
  and the server answers `needs_duplicate_confirmation`, the card switches
  to the duplicate notice and waits for a second tap. `unknown` shows "No
  puedo saber si ya la tenés" and behaves as not-owned (the server gate
  still decides).

**Count on "Otras ediciones"**: the number of editions is only known after
the on-demand versions request (026: zero versions requests by default,
test-pinned). The button therefore shows a count only once it is known; the
spec's FR-016 is worded accordingly.

## R14 — Home screen and on-device shell (FR-043)

**Decision**: `vite-plugin-pwa` (dev dependency) in `generateSW` mode:
precache the build's shell assets only, `navigateFallback` to
`/app/index.html`, **no runtime caching** and `/api/` excluded, so no
collection data is ever stored. Manifest: `name`, `short_name`,
`start_url: /app/`, `scope: /app/`, `display: standalone`, icons, theme
colors from the design tokens. Update flow: `registerType: 'prompt'` — when a
new worker is waiting the shell shows "Hay una versión nueva · Recargar".
With no service worker (a phone on plain HTTP) the app is a normal page:
every asset is fetched from the server and the hashed file names deliver new
versions on the next load.

**Rationale**: service workers require a secure context; on
`http://192.168.x.x` they do not register, on `localhost` they do. The
owner's decision is to validate what plain HTTP allows on the phone and the
rest on the development machine. A generated precache list is the part not
worth hand-writing.

## R15 — What stays client-side state (brief: "Sesión agrupada")

**Decision**: Scan-session grouping, the composer mode, unsent messages and
their retry, and the offer card are client state. After a reload the thread
is rebuilt from the server: `chat/v1/history` (messages, blocks, pending
plan) and `scan/v1/session` (this server session's outcomes, shown as one
finished session card placed after the history) — FR-019's allowed
degradation. Nothing is written to `localStorage` except a schema-versioned
`ui` key for non-data preferences (none in D2).

## R16 — Tests and guards

- **Backend** (pytest, no live calls, existing fixtures and
  `FakeDiscogsClient`): per-section contract tests; a legacy-vs-v1
  equivalence test driving one scripted full cycle through both route sets
  on twin apps and comparing responses, journal and snapshot (SC-005); the
  gated skip; capability refusal; plan-from-scans (gate, not-found ids,
  folder rules, expiry of a previous plan, execution through the unchanged
  confirm); blocks (verbatim-traceability audit, SC-006; no blocks ⇒ plain
  reply); platform status mapping table; the OpenAPI snapshot test; 029's
  two-user suite re-run over the v1 routes (SC-011); new guards: sections do
  not import each other; `scan/`, `web/`, `snapshot/`, `tools/`, `discogs/`
  do not import `api/`; `api/` reads no per-user settings field (the 029
  pinned-readers guard passes unmodified because the scan folder id is
  passed in by `tenancy/context.py`, which already reads it).
- **Frontend** (Vitest): reducer tests for every transition of the
  prototype's state machine; component tests per card against MSW handlers
  typed by the generated schema; structural guards (cross-feature imports,
  no legacy `/api/` paths, no Discogs host or URL building, no secrets,
  banned terms, string literals outside the catalog, raw `<button>` outside
  the touch primitives); `typecheck` and the schema-drift check.
- **Pre-existing tests**: all 805 pass unmodified. The only pre-existing
  source files edited are `tenancy/context.py` (one call), `web/chat.py`
  (three default-off seams), `tools/organize.py` (helper extraction, behavior
  pinned by its existing tests), `models.py` + `snapshot/sync.py` (R9),
  `settings.py` (one field), `cli.py` (one banner line).

## R17 — Dependencies and settings

- **Python**: no new dependency (FastAPI's static file support and OpenAPI
  generation are already in the tree).
- **Settings**: one new field, `COLLECTION_AGENT_WEB_APP_DIR` (deployment
  configuration, not per-user; documented default; absent directory ⇒
  today's behavior).
- **Node**: a new toolchain prerequisite for building `collection-web/`
  only (Node 20+). `package-lock.json` is committed.
