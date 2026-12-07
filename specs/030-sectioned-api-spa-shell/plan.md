# Implementation Plan: Sectioned API and conversation-first collection app

**Branch**: `030-sectioned-api-spa-shell` | **Date**: 2026-12-07 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/specs/030-sectioned-api-spa-shell/spec.md`; UX input `docs/ux/collection_app_ux_brief_d2.md` (screens B1–B7, prototype state machine)

## Summary

Roadmap item D2. Two deliverables that meet at one published contract:

1. **Backend — a sectioned, versioned API** (`/api/{scan,chat,collection}/v1/`,
   `/api/platform/v1/`) in a new `collection_agent/api/` package, mounted on
   each user context's existing app. Existing capabilities are exposed by
   registering the **same endpoint functions** under the versioned paths
   (research R1), so behavior, gates and state are shared by construction
   and `scan/server.py` / `web/server.py` stay untouched. Additions the new
   experience needs: platform `me` + `status` (with "N sin sincronizar"),
   capability enforcement, a gated skip, server-built structured answer
   blocks, a move plan built from the session's scanned records, a live
   folders list, and an optional cover thumbnail on snapshot records.
2. **Frontend — `collection-web/`**, a new component: a React single-page
   app that is one conversation thread (UX direction B), organized in
   sections behind a registry, typed from the backend's published OpenAPI
   description, served by the backend at `/app/`, installable to the home
   screen.

The existing tabbed page and its endpoints are unchanged and remain the
fallback. Local mode only.

## Technical Context

**Language/Version**: Python ≥ 3.12 (`collection-agent`); TypeScript 5.7 on Node 20+ (`collection-web`)
**Primary Dependencies**: backend — FastAPI, pydantic v2, pydantic-settings, httpx, openai (all existing; **no new Python dependency**). Frontend — React 18, Vite 5, Tailwind 3, `lucide-react`, `clsx`; dev: Vitest 2, Testing Library, jsdom, MSW 2, `openapi-typescript`, `vite-plugin-pwa`
**Storage**: unchanged — JSON snapshot + JSONL journals under `collection-agent/data/`; one optional field added to snapshot records (`thumb_url`). The app stores no data on the device
**Testing**: `pytest` (backend, no live calls, existing fakes); `vitest` + structural guard tests (frontend, no backend needed)
**Target Platform**: backend — the owner's laptop / existing container, LAN; app — mobile browsers (iOS Safari, Android Chrome) first, desktop browsers second
**Project Type**: web application — existing Python service + new browser SPA as a separate component
**Performance Goals**: home-screen icon → camera one tap away in < 5 s on the LAN (SC-010); thirty scans in one session without the thread degrading; platform status poll costs zero Discogs requests
**Constraints**: all 805 pre-existing tests pass unmodified; existing endpoints' responses unchanged; `scan/server.py` and `web/server.py` zero diff; 027 packaging guards and 029 tenancy guards pass unmodified; plain-HTTP LAN (no service worker on the phone); no secrets in the app; Discogs 60 req/min shared budget
**Scale/Scope**: one user, a handful of devices, one process; ~15 versioned routes (11 re-registered, 4 new + 2 platform); app ≈ 7 screens/surfaces (B1–B7), ~14 thread item kinds

No NEEDS CLARIFICATION remain; all were resolved in `research.md` (R1–R17).

## Constitution Check

*GATE: evaluated before Phase 0 and re-evaluated after Phase 1 — PASS both times, with one planned amendment.*

| Principle | Applies? | Assessment |
|---|---|---|
| I. Layered, contract-first data | Indirectly | No ETL/DuckDB change. The contract-first spirit is applied to the HTTP surface: four new contract documents precede code; the published OpenAPI file is pinned by a test. |
| II. Streaming, bounded memory | No | No ETL work. |
| III. Reproducible runs | No | No pipeline run. Scan journals and sync journals unchanged. |
| IV. Data quality gates | No | — |
| V. Agent-friendly analytics surface | No | The analytics `agent/` is untouched. |
| **VI. Components & Contracts** | **Yes** | A fifth component, `collection-web/`, with its own manifest. Coupled to `collection-agent` only through published contract files and the HTTP API; no cross-component imports in either direction; each side builds and tests without the other. **Requires the PATCH amendment** adding it to the component list (v1.2.1 → v1.2.2) — a task of this feature (FR-048). Static enforcement: a frontend guard (no imports outside the component) and a backend guard (`collection_agent` never references `collection-web` sources; it reads only a configured build directory). |
| VII(a). Configuration sources | Yes | One new setting, `COLLECTION_AGENT_WEB_APP_DIR`, settings-sourced with a default that reproduces today's behavior when the directory is absent. No hard-coded paths, hosts or model ids. The frontend's only environment value is the dev proxy target. |
| VII(b). Prompt-authoring discipline | Yes | The system prompt is untouched. The new per-turn reminder is a formatting instruction (do not enumerate; the app renders the list) — no catalog/attribute prose. |
| VII(c). Read-only runtime mechanics | Marginal | The app is read-only with respect to the device (stores nothing). Documented in `contracts/web-app.md` §3. |

**Gate result**: PASS. The only governance action is the Principle VI
component-list amendment, already required by the spec.

## Project Structure

### Documentation (this feature)

```text
specs/030-sectioned-api-spa-shell/
├── spec.md
├── plan.md                 # this file
├── research.md             # R1–R17
├── data-model.md
├── quickstart.md           # run + checks + owner live-validation checklist
├── checklists/requirements.md
├── contracts/
│   ├── platform-api.md                       # NEW (+ common rules for all sections)
│   ├── scan-api-v1.md                        # NEW (successor of 022 scan-api)
│   ├── chat-api-v1.md                        # NEW (successor of 028 web-ui-api §2)
│   ├── collection-api-v1.md                  # NEW (successor of 028 web-ui-api §3)
│   ├── web-app.md                            # NEW (component boundary, hosting, UI obligations)
│   ├── amendment-017-snapshot-schema-2.md    # + optional thumb_url
│   ├── amendment-017-agent-tools-5.md        # deltas 16–17
│   ├── amendment-017-discogs-consumption-6.md
│   └── amendment-successors.md
└── tasks.md                # /speckit-tasks — NOT created here
```

### Source Code (repository root)

```text
collection-agent/
├── contracts/                                   # NEW — published files other components may read
│   ├── collection-api-v1.openapi.json           #   generated, test-pinned
│   └── catno-normalization.vectors.json         #   shared test vectors
├── src/collection_agent/
│   ├── api/                                     # NEW package
│   │   ├── compose.py          # mount_sectioned_api(app, …): the one composition point
│   │   ├── legacy.py           # look up existing endpoint functions by (method, path)
│   │   ├── errors.py           # the error envelope + ErrorEnvelope model for OpenAPI
│   │   ├── openapi.py          # sectioned_openapi(app); `python -m` exporter
│   │   ├── static.py           # serve the built app at /app/ (SPA fallback, cache headers)
│   │   ├── platform/           # capabilities.py, models.py, routes.py (me, status)
│   │   ├── scan/               # routes.py (re-register + gated skip)
│   │   ├── chat/               # routes.py, models.py, blocks.py, extras.py, from_scans.py
│   │   └── collection/         # routes.py, models.py (status, sync, folders)
│   ├── tenancy/context.py      # EDIT: one call to mount_sectioned_api after create_web_app
│   ├── web/chat.py             # EDIT: three default-off seams (turn_reminder, turn_observer, park_plan)
│   ├── tools/organize.py       # EDIT: extract shared folder-resolution helper
│   ├── models.py               # EDIT: CollectionRecord.thumb_url
│   ├── snapshot/sync.py        # EDIT: instance pass fills thumb_url
│   ├── settings.py             # EDIT: web_app_dir
│   ├── cli.py                  # EDIT: one banner line (app address / not built)
│   ├── scan/                   # UNTOUCHED
│   └── web/server.py           # UNTOUCHED
└── tests/
    ├── unit/                   # NEW: test_api_guards, test_api_openapi_snapshot,
    │                           #   test_api_blocks, test_api_platform_status,
    │                           #   test_api_capabilities, test_api_static,
    │                           #   test_snapshot_thumb, test_catno_vectors
    └── integration/            # NEW: test_api_scan_v1, test_api_chat_v1,
                                #   test_api_collection_v1, test_api_equivalence,
                                #   test_api_plan_from_scans, test_api_two_users

collection-web/                                  # NEW component
├── package.json, package-lock.json, tsconfig*.json, vite.config.ts,
│   tailwind.config.ts, postcss.config.js, index.html, README.md
├── public/                     # icons
├── src/
│   ├── main.tsx, App.tsx
│   ├── platform/
│   │   ├── api/                # schema.d.ts (generated), client.ts, errors.ts
│   │   ├── i18n/es.ts          # the only place with user-visible text
│   │   ├── ui/                 # tokens.ts, Button, IconButton, Row, Sheet, Card
│   │   ├── capabilities.tsx    # me + enabled sections
│   │   ├── status.ts           # platform status polling
│   │   └── registry.ts         # SectionDefinition + registration
│   ├── thread/                 # model.ts, reducer.ts, Thread.tsx, Header.tsx, Composer.tsx
│   ├── account/                # Account.tsx (shell for section blocks)
│   └── features/
│       ├── scan/               # index.ts (SectionDefinition), MatchCard, SessionCard,
│       │                       #   EditionsSheet, HowToFind, api.ts, reducer.ts, why.ts
│       ├── chat/               # index.ts, Bubble, RecordRows, PlaylistCard, PlanCard,
│       │                       #   MoveOffer, FolderPicker, Suggestions, api.ts, reducer.ts
│       └── collection/         # index.ts, headerText.ts, SyncLine, AccountBlock, api.ts
└── tests/                      # reducer/, components/, guards/, msw handlers

.specify/memory/constitution.md                  # EDIT: Principle VI component list (v1.2.2)
docs/collection_agent_distribution_roadmap.md    # EDIT: §3.8 + D2 definition (FR-048)
CLAUDE.md, README.md                             # EDIT: component list + merged-state block (single-PR flow)
```

**Structure Decision**: an existing Python component grows one package
(`api/`) composed over the unchanged `scan/` and `web/` packages, and a new
top-level frontend component is added beside it. The two meet only at
`collection-agent/contracts/` (published files) and at run time over HTTP.
Inside the app, the section boundary of the API is mirrored by
`features/{scan,chat,collection}` with a registry instead of a navigation.

## Design notes (how the pieces fit)

- **Order of work that keeps `main` green**: backend first (it is fully
  testable without the app), then the published OpenAPI file, then the app
  shell + platform layer, then features in the spec's priority order (scan →
  chat → collection/account → errors → home screen), then governance docs.
- **Shared state, two route sets**: nothing is duplicated. The equivalence
  test (R16) runs the 028/029 scripted cycle through legacy routes on one
  app and v1 routes on its twin and compares everything.
- **The three places behavior is genuinely new on the server**: blocks (R6),
  plan-from-scans (R7), platform status (R8). Each has its own contract
  section and its own test file; none touches a write path's gate.
- **The cover-thumbnail field (R9)** is the only persisted-format change and
  is optional; it is the one decision here that widens the spec (FR-050
  amended) — flagged for the owner.
- **Cross-section flow without cross-section imports**: the move offer after
  a scan session is a thread event (`scan/sessionFinished`) handled by the
  chat feature, and on the server a Chat-section route that receives the
  core `ScanSession` by injection.
- **Language**: the app renders from codes and structure, never from the
  server's English messages (R12), so no server string changes.

## Risks

| Risk | Mitigation |
|---|---|
| Re-registered endpoint functions produce a poor OpenAPI description (handlers return `JSONResponse` for errors) | Explicit `response_model` + `responses` at registration; the snapshot test makes the description reviewable in the PR |
| Rows in a records block disagree with what the reply text says (model narrowed the listing in prose) | Per-turn reminder to describe the listing, block shows its own count; accepted limit recorded in R6; revisit if seen in validation |
| Plain HTTP on the phone: no service worker, install prompt may be a plain shortcut | Owner decision: validate what the phone allows, the rest on `localhost`; the app is fully functional without a service worker |
| Mobile keyboard / long-thread layout untested in the design | Explicit checklist items; composer and session buttons pinned to the visual viewport; thirty-scan run in validation |
| The app and the existing page drift apart in capability | Parity audit task against the 028 contract routes; equivalence test on the server |
| Node toolchain is new to the repo's CI/dev flow | Lockfile committed; `npm run check` is one command; backend is unaffected when the app is not built (SC-012) |

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| A fifth top-level component (`collection-web/`) | The roadmap's distribution plan needs an application shell (sign-in, account, admin, usage) that a single static page cannot host, and the owner decided the current UX cannot be distributed | Growing `scan/static/index.html` further: no build, no types, no section boundary, and the page's guard-tested structure would have to be rewritten anyway. Extending `frontend/`: that component belongs to the analytics agent and must not couple to `collection-agent` (Principle VI) |
| Edits under `web/chat.py`, `tools/organize.py`, `snapshot/sync.py` despite the "composition, not modification" tradition | Blocks need the turn's tool results under the chat lock; plan-from-scans must share folder rules with `propose_moves`; covers need one field from data the sync already fetches | Thread-local recorders / duplicated folder logic / per-row cover requests — each avoids an edit by adding hidden control flow, a second copy of a rule, or Discogs requests. All three edits are additive and default-preserving, pinned by the unmodified existing tests |
