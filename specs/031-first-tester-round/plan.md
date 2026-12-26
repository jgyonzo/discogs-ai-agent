# Implementation Plan: First external tester round

**Branch**: `031-first-tester-round` | **Date**: 2026-12-25 | **Spec**: [spec.md](spec.md)
**Input**: Feature specification from `/specs/031-first-tester-round/spec.md`

## Summary

Make the app's two kinds of answers trustworthy for a new person. **Chat**:
the listing tool accepts "everything" (no criterion, or a folder word that
means all), an empty local copy with pending records is reported as such,
and every answer receives the collection's current facts from the same
function the header uses. **Scan**: every search result is judged against
what was read from the photo by a new pure matching module; contradicting
results are discarded and the ladder continues; what is kept is ordered by
agreement, exact catalog, physical before digital; when nothing exact
survives, a few looser searches return *possibilities* in a separate field.
Reading failures get a kind, one card and a journal line. The app shows what
was read, says what to photograph, separates editions from other results,
and stops repeating the ownership notice inside a session. Everything is
additive on the wire; the tabbed page is not edited. Two new settings, zero
new dependencies.

**Component(s) touched**: `collection-agent` (shared search, tools, v1 API,
session) and `collection-web` (scan feature, texts). `etl/`, `agent/`,
`frontend/` untouched.

## Technical Context

**Language/Version**: Python 3.12 (backend); TypeScript 5 / React 18 (app)
**Primary Dependencies**: FastAPI, httpx, openai SDK, pydantic; Vite 5, Tailwind 3, Vitest + Testing Library + MSW — **zero new dependencies** (string similarity is `difflib`, normalization is `unicodedata`, both standard library)
**Storage**: existing files only — snapshot, live-writes marker, scan-session journals. The journal gains optional fields and one new use of an existing outcome.
**Testing**: `cd collection-agent && pytest` (940 today; about +80), `cd collection-web && npm run check` (207 today; about +35). No live calls in either suite; fixtures recorded as text from the 2026-12-25 replay.
**Target Platform**: unchanged — local mode, one user, phone on the home LAN
**Project Type**: backend component + web app component, coupled by the published API description
**Performance Goals**: a scan whose first search agrees makes one Discogs request, as today; worst case bounded by a settings-sourced budget (default 7); chat unchanged
**Constraints**: additive API; `candidates[0]` keeps 026's meaning; tabbed page untouched; every write keeps its gate; no tester image in the repository; pre-existing tests changed only with a listed reason
**Scale/Scope**: 1 new backend module, about 10 edited backend modules, 2 new settings; 1 new app component kind (possibilities list) and edits in the scan feature and the text catalog; 6 contract documents

## Constitution Check

*Constitution v1.2.2.*

| Principle | Verdict | Notes |
|---|---|---|
| I. Layered contract-first data | N/A–PASS | No ETL layer. Contract-first for the surfaces touched: one new contract and five amendments written at plan time |
| II. Streaming/bounded memory | N/A | |
| III. Reproducible runs | N/A–PASS | ETL-scoped. The eval's replay mode stays the instrument for search changes |
| IV. Data quality gates | N/A | |
| V. Agent-friendly surface | N/A | Published DuckDB untouched |
| VI. Components & contracts | PASS | `collection-web` reads only the published API description and the catalog-normalization vectors; the description is regenerated in the same change. No cross-component import |
| VII(a) Config sources | PASS | Two new settings (search budget, track-list checks). Similarity thresholds, format words and "everything" words are domain constants (025 precedent), listed in `contracts/scan-matching.md` |
| VII(b) Prompt authoring | PASS | No catalog or attribute prose added. The facts line is the user's own collection state at request time, built by the server; the one prompt edit narrows an existing procedural rule |
| VII(c) Read-only mechanics | N/A | |
| Secrets constraint | PASS | Journaled failure detail is an exception message cut to length; the secrets audit already forbids credentials in exceptions. No new secret site |
| Workflow gates | PASS | Spec → plan artifacts committed per phase |

**Post-design re-check**: PASS — Complexity Tracking stays empty.

## Project Structure

### Documentation (this feature)

```text
specs/031-first-tester-round/
├── spec.md
├── tester-feedback.md        # the input record, with the replays
├── plan.md                   # this file
├── research.md               # R1–R16 + recorded readings
├── data-model.md
├── quickstart.md             # run, live checks, owner checklist
├── contracts/
│   ├── scan-matching.md                        # NEW — the matching rules
│   ├── amendment-scan-api.md                   # 022 scan-api delta 6 = scan-api-v1 delta 1
│   ├── amendment-022-scan-journal-2.md
│   ├── amendment-017-agent-tools-6.md          # deltas 19–22
│   ├── amendment-chat-api-v1.md                # delta 1
│   └── amendment-017-discogs-consumption-7.md
├── checklists/requirements.md
├── tasks.md                  # T001–T061
└── test-changes.md           # written during implementation (T058)
```

### Source Code (repository root)

```text
collection-agent/
├── src/collection_agent/
│   ├── scan/
│   │   ├── matching.py           # NEW: normalize, agree, judge, order, digital_only
│   │   ├── search.py             # ladder continues past discarded rungs; label retry;
│   │   │                         #   track-list check; looser searches; budget;
│   │   │                         #   find_matches() + find_candidates() wrapper;
│   │   │                         #   ownership trust inside a session
│   │   ├── models.py             # Candidate.agreement/.digital_only;
│   │   │                         #   ScanResponse.possibilities/_kind;
│   │   │                         #   ScanCycleOutcome.search (optional)
│   │   ├── vision.py             # VisionExtractionError.kind
│   │   ├── session.py            # own-write baseline for the ownership check
│   │   └── server.py             # possibilities registered and kept open; failure
│   │                             #   kinds → codes; failures journaled; search trace
│   ├── tools/
│   │   ├── browse.py             # criteria optional = all; "everything" folder words;
│   │   │                         #   unknown_folder
│   │   └── common.py             # pending_only block
│   ├── prompts/system.md         # "within one answer"
│   ├── api/
│   │   ├── chat/routes.py        # collection facts line; moved_instance_ids
│   │   ├── chat/extras.py        # remembers moved instances per plan result
│   │   ├── chat/models.py        # history entry field
│   │   └── compose.py            # passes the state provider to the chat section
│   ├── settings.py               # 2 new fields
│   └── contracts/collection-api-v1.openapi.json   # regenerated
└── tests/
    ├── fixtures/tester_round/    # NEW: recorded readings + Discogs payloads (text)
    ├── unit/                     # matching rules table; digital_only; filter "all";
    │                             #   pending_only; vision kinds; session baseline
    └── integration/              # the tester's cases end to end; possibilities add;
                                  #   failure journaling; facts line; budget

collection-web/
├── src/
│   ├── features/scan/
│   │   ├── ReadValues.tsx        # NEW: "Leí en tu foto"
│   │   ├── Possibilities.tsx     # NEW: list to choose from
│   │   ├── MatchCard.tsx         # read values; unverified and digital-only notices
│   │   ├── HowToFind.tsx         # read values; prefilled name; one failure card
│   │   ├── EditionsSheet.tsx     # editions / other results
│   │   ├── SessionCard.tsx       # no move button for moved records
│   │   └── model.ts, reducer.ts, actions.ts, api.ts, why.ts
│   ├── platform/i18n/es.ts       # new texts; greeting
│   └── platform/api/schema.d.ts  # regenerated
└── tests/                        # reducer, components, error wording for new codes
```

**Structure Decision**: one new pure module holds every matching rule, so the
rules have a table-driven test and one contract. `scan/server.py` is edited:
the reading-failure path and the possibilities registration live in its
handlers, which both the tabbed page's routes and the v1 routes share by
construction (030 R1). 030's "zero edits under `scan/`" was that feature's
constraint; 024–026 edited the same files for the same reason this one does.

## Design highlights (what tasks will encode)

1. **Characterization first** (029 precedent). Before any change: pin
   today's results for the recorded readings (the six wrong suggestions
   included), the chat tools' answers on an empty-and-stale snapshot and on
   empty criteria, and the error body of a failed reading. The tests that
   pin wrong behavior are then changed on purpose, each in the commit that
   fixes it, and listed.
2. **Fixtures.** A capture script records, for each reading in research's
   appendix, every Discogs request the new ladder makes and its response,
   as JSON. Tests replay them with a fake client keyed by request.
3. **`scan/matching.py`** per `contracts/scan-matching.md`, table-tested:
   each row of the contract's examples is a test case.
4. **Ladder** (R6, R7): `find_matches` returns suggestion-grade candidates,
   possibilities, the rungs tried and a trace; `find_candidates` wraps it.
   Budget enforced in one place.
5. **Response and journal** (R9, R11): additive fields; possibilities stay
   open and addable; failures journaled with a kind; search trace on the
   outcome line.
6. **Chat** (R1–R3): tool repairs; `pending_only`; facts line from
   `collection_state`; prompt scope.
7. **Ownership inside a session** (R12).
8. **App** (R10, R13, R14): read values, possibilities list, single failure
   card with two wordings, editions split, moved records, greeting and hint.
   All text in the catalog; the existing guards apply to the new components.
9. **Published description** regenerated; app types regenerated; the
   schema-drift check passes.
10. **Live checks** recorded in the quickstart: ten-conversation runs for the
    three chat questions; the five frames three times; the owner's eval
    replay before and after.

## Risks

| Risk | Mitigation |
|---|---|
| A correct catalog match discarded because the "title" read is a track name | Track-list check before discarding an exact match (R6); control cases in the fixtures; owner's eval replay must show zero hit-to-miss (SC-005) |
| More Discogs requests per scan | One request when the first search agrees; hard budget; governed client and shared rate budget |
| Thresholds tuned on five frames | Stated as such; the replay on the owner's 94-image run is the wider check; constants live in one module |
| The tabbed page shows "no results" where the new app shows possibilities | Accepted and recorded (R9); the owner waived that page in 030 |
| Abandoned possibility scans journal `skipped` instead of `no_match` | Recorded in the journal amendment |
| The facts line makes the model repeat the sync status in every answer (030 replay 8) | The line states facts only; 030's instruction not to mention sync status stays as the last word on that; checked in the live runs |

## Complexity Tracking

*No constitution violations — table intentionally empty.*
