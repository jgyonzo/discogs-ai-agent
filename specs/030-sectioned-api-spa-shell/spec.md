# Feature Specification: Sectioned API and web app shell at parity

**Feature Branch**: `030-sectioned-api-spa-shell`
**Created**: 2026-12-05
**Status**: Draft
**Input**: User description: "Roadmap item D2 of `docs/collection_agent_distribution_roadmap.md` — sectioned API and SPA shell at parity (Phase 0, local mode only; independent of the already-merged D1 / 029 tenancy seam). (1) A sectioned, versioned HTTP API over the existing behavior: one router per section (scan, chat, collection) plus a platform endpoint that returns the current user and which sections are enabled for them; each section has its own contract and version, additive-only within a version, sections never depend on each other; built by composition over the unchanged core; the existing unversioned endpoints and the static tabbed page stay mounted and unchanged. (2) A new, fifth, independently built component `collection-web/`: a mobile-first single-page app installable to the home screen, with a platform layer, a section registry that drives navigation, and self-contained scan / chat / collection features that do not import each other; client types generated from the backend's published schema so contract drift fails the build; it talks to the backend only through the published HTTP contract. (3) Feature parity with today's 028 tabbed LAN page across Scan, Chat and Collection. Local mode only: no login, no database, no hosted deployment, no Discogs OAuth, no usage metering (D3–D6); Account and Admin sections are not built. Requires a PATCH amendment to Constitution Principle VI. Done when the owner completes the 028 validation checklist from the new app on the LAN, from a phone, with the existing tabbed page still working unchanged alongside it. Design tension to surface: D1 chose one app instance per user context built by the unchanged web app factory, which the roadmap flagged as harder to version by section."

## Context

The collection agent's web surface today is one hand-written page with three
tabs (Scan | Chat | Collection), served by the same process that owns the
scan, chat and sync behavior (features 022, 026, 028). The page and its
endpoints grew together: the endpoints are unversioned, they are documented as
one surface, and the page is a single file. That was the right shape for a
single-owner LAN tool.

The owner now wants to distribute the app to a small group of trusted people
(`docs/collection_agent_distribution_roadmap.md`). Two things about the
current web surface block that:

- **Nothing can change in one section without risk to the others.** A rework
  of Scan, Chat or Collection would touch the shared page and the shared
  endpoint surface. The roadmap requires that each section can be updated
  independently, without a disruptive change elsewhere.
- **The page has no place for what comes next.** Sign-in, a pending-approval
  screen, an account page, an admin page, a usage banner and per-user section
  roll-out (D3, D5, D6) all need an application shell that the single static
  page does not have.

This feature builds the two structures those later items attach to — a
versioned API split by section, and a new web app organized in the same
sections — and proves them by reaching **parity**: everything the owner does
today in the tabbed page can be done in the new app, with the same outcomes.
It adds no new capability for the owner. It runs in local mode only, behind
the same trusted-LAN, no-login posture as today.

It is the sibling of D1 (feature 029), which built the same kind of seam on
the data side. D1 and D2 together are the foundation D3 (identity and access)
needs.

Terms used throughout:

- **Section** — one area of the product that must be able to evolve on its
  own: Scan, Chat, Collection. (Account and Admin are later sections.)
- **Sectioned API** — the backend's HTTP surface split by section, each
  section with its own version number and its own contract document.
- **Platform** — what is shared by all sections and belongs to none: who the
  current user is, which sections they may use, and app-wide status.
- **New app** — the new web client, a separate component named
  `collection-web/`.
- **Existing page** — today's tabbed page and its unversioned endpoints.
- **Parity** — the same user-visible capabilities and the same outcomes on
  Discogs, in the local snapshot and in the journals; not pixel-identical
  presentation.
- **Section registry** — the single list, in the new app, that declares which
  sections exist and drives the navigation.

## Clarifications

### Session 2026-12-05 (owner decisions at specification time)

- **Home-screen install over the plain-HTTP LAN (FR-027).** The app is built
  complete in this feature — home-screen identity and the on-device app
  shell — but phone browsers allow the on-device shell (and, on some phones,
  the install prompt itself) only on secure addresses, and the home LAN
  serves plain HTTP. Decision: validate on the LAN what the phone allows,
  verify the on-device shell on the development machine's own address and in
  automated checks, and defer the full installed experience on a phone to D4,
  where TLS exists. This feature adds no local HTTPS; 022's network stance is
  untouched.
- **Container packaging (FR-040).** The container image stays as it is and
  keeps serving the existing page only. Packaging the new app into the image
  belongs to D4, where the roadmap places the image rework. The container
  item of 028's checklist is therefore validated for the existing page only.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The owner scans and adds records from the new app (Priority: P1)

The owner opens the new app on their phone over the home LAN, takes a photo of
a record, sees the selected match with its alternatives and Discogs links, and
adds it to their collection — exactly as in the existing page.

**Why this priority**: Scan is the most-used flow on the phone and the one
with the most interaction states (selected match, alternatives, other
pressings, duplicates, supersede). If Scan reaches parity, the shell, the
platform layer and one full section are proven end to end. It is a usable
slice on its own.

**Independent Test**: With only the Scan section present in the new app, the
owner completes the 022/026 scan flow on a phone and the record appears in
their Discogs collection and in the session journal.

**Acceptance Scenarios**:

1. **Given** the new app open on a phone, **When** the owner captures a photo
   with the phone's camera, **Then** a selected match is shown with its
   master, its alternatives, and links to the release and master pages on
   Discogs.
2. **Given** a result is shown, **When** the owner asks for other pressings,
   **Then** the additional pressings appear with an honest "showing N of T"
   count, and an empty result says which kind of empty it is (all already
   shown, or none found).
3. **Given** a candidate the owner already owns, **When** they tap add,
   **Then** the app shows the duplicate state and requires a second,
   explicit confirmation before anything is written.
4. **Given** an add-confirmation step is open on one candidate, **When** the
   owner cancels it, **Then** only that step is backed out; the scan and its
   other candidates stay available.
5. **Given** no candidate is right, **When** the owner chooses "none of
   these", **Then** the scan is closed as skipped and nothing is written to
   Discogs.
6. **Given** an identification is in flight, **When** the owner starts a new
   scan, **Then** the earlier one is superseded and its late result is never
   shown.
7. **Given** a photo gave no usable match, **When** the owner types a manual
   search, **Then** candidates are shown and can be added through the same
   gate.
8. **Given** a successful add, **When** the owner looks at the Collection
   section, **Then** the snapshot is reported as out of date, as it is today.

---

### User Story 2 - The owner chats and confirms folder moves from the new app (Priority: P1)

The owner asks questions about their collection in the new app and gets the
same answers as in the existing page. When they ask to move records between
folders, a confirmation card appears and nothing is written until they
confirm.

**Why this priority**: Chat carries the only other write path (folder moves)
and its confirmation gate is a safety property, not a convenience. Parity
without the gate would be a regression in safety.

**Independent Test**: With only the Chat section present, the owner asks a
collection question, requests a folder move, cancels it (nothing changes on
Discogs), repeats it and confirms (records move; the snapshot still reads
complete).

**Acceptance Scenarios**:

1. **Given** a synced collection, **When** the owner asks a question in the
   new app, **Then** the answer matches what the existing page gives for the
   same snapshot, in the language of the question.
2. **Given** the owner asked to move records, **When** the plan is proposed,
   **Then** a confirmation card is shown and nothing has been written.
3. **Given** a confirmation card, **When** the owner cancels, **Then** the
   card is cleared and Discogs is unchanged; **When** they confirm instead,
   **Then** per-record outcomes are shown and the snapshot remains complete.
4. **Given** a confirmation card, **When** the owner sends another message
   instead of confirming, **Then** the plan is voided and a later confirm of
   the old card is refused.
5. **Given** a chat turn is in flight, **When** a second message is sent
   (for example from a second device), **Then** it is refused with a clear
   "busy" message and the conversation is not corrupted.
6. **Given** a conversation in progress, **When** the owner reloads the app
   or reopens it from the home screen, **Then** the transcript and any
   pending card reappear.
7. **Given** the snapshot is missing or out of date, **When** the owner opens
   Chat, **Then** a banner says so and offers to start a sync.
8. **Given** a chat turn fails, **When** the error is shown, **Then** the
   conversation stays usable for the next message.

---

### User Story 3 - The owner checks status and syncs from the new app (Priority: P1)

The owner sees the state of their local snapshot, follows a link to their
collection on Discogs, starts a sync and watches its progress — while Scan and
Chat stay usable.

**Why this priority**: Without sync the other two sections cannot be kept
fresh from the phone, and the "add → sync → ask about it" loop is the
standard flow validated in 028.

**Independent Test**: With only the Collection section present, the owner
starts a sync from the new app, watches it finish, and sees updated counts
with no server restart.

**Acceptance Scenarios**:

1. **Given** a snapshot exists, **When** the owner opens Collection, **Then**
   they see its state (complete, partial, out of date, or absent), its
   counts, and a link to their collection on Discogs.
2. **Given** no sync is running, **When** the owner starts one, **Then**
   progress is shown until it ends, and the final state is reported
   honestly: complete, partial, failed, or "a change landed mid-sync — sync
   again".
3. **Given** a sync is running, **When** the owner starts another (from the
   app, from a second device, or by asking chat), **Then** it is refused
   with a clear "already running" message and no second run starts.
4. **Given** a sync is running, **When** the owner is on any section,
   **Then** an indication that a sync is in progress is visible, and Scan
   and Chat still work.
5. **Given** a record was added during a running sync, **When** the sync
   ends, **Then** the app never reports "complete" for it, and a follow-up
   sync brings the snapshot to complete.

---

### User Story 4 - The new app lives on the phone's home screen (Priority: P2)

The owner adds the new app to their phone's home screen and opens it from
there like any other app, landing on the section they use.

**Why this priority**: The roadmap's target is "a friend, from their phone,
without touching a terminal". An app-like entry point is part of that, but
the three sections deliver their value in a browser tab without it.

**Independent Test**: On a phone, the owner adds the app to the home screen,
opens it from the icon, and completes one scan.

**Acceptance Scenarios**:

1. **Given** the new app open in the phone's browser, **When** the owner
   adds it to the home screen, **Then** it appears with its own name and
   icon.
2. **Given** the app was opened from the home screen, **When** the owner
   uses the camera capture, **Then** the phone's native camera opens as it
   does in the existing page.
3. **Given** the server is unreachable, **When** the owner opens the app,
   **Then** it says it cannot reach the server; it never shows stale
   collection data as if it were current.
4. **Given** a new version of the app was published, **When** the owner next
   opens it, **Then** they get the new version without clearing data by
   hand.

*(Over the home LAN's plain-HTTP address, scenarios 1 and 2 are validated on
the phone as far as the phone allows; scenarios 3 and 4 depend on the
on-device shell and are verified on the development machine and by automated
checks — see FR-027.)*

---

### User Story 5 - A section can be changed without touching the others (Priority: P2)

A future maintainer reworks one section — a new Scan result layout, a
breaking change to the Chat contract — and ships it without editing, breaking
or re-validating the other sections.

**Why this priority**: This is the structural reason the feature exists. It
is P2 only because it is proven by guards and tests rather than by something
the owner does on a phone.

**Independent Test**: Automated checks fail when a section reaches into
another (on the backend and in the new app), and pass when a second version
of one section's API is added alongside the first.

**Acceptance Scenarios**:

1. **Given** the sectioned API, **When** a second version of one section is
   introduced in a test, **Then** the first version of that section and every
   other section keep answering unchanged.
2. **Given** the backend's section code, **When** one section is made to
   depend on another, **Then** an automated check fails.
3. **Given** the new app's section code, **When** one section is made to
   import from another, **Then** an automated check fails.
4. **Given** a backend contract changes in a way the new app does not
   handle, **When** the new app is built, **Then** the build fails rather
   than the app failing on a phone.
5. **Given** the section registry, **When** a section is added or removed
   from it, **Then** the navigation follows with no other edit to the shell.

---

### User Story 6 - Sections are shown per user (Priority: P3)

The new app asks the backend who the current user is and which sections they
may use, and shows only those. In local mode this is always the owner with
every section — but the mechanism is the one D3 and later roll-outs rely on.

**Why this priority**: Nothing visible changes for the owner today. The value
is that D3 (identity) and the roadmap's "roll a reworked section out to the
owner first" have a place to plug in without reshaping the app.

**Independent Test**: In an automated test where the backend reports one
section as not enabled, the new app does not show it in the navigation and
does not open it by direct address.

**Acceptance Scenarios**:

1. **Given** local mode, **When** the new app starts, **Then** it shows the
   owner as the current user with Scan, Chat and Collection enabled.
2. **Given** a backend that reports a section as not enabled, **When** the
   app starts, **Then** that section is absent from the navigation and a
   direct address to it shows a clear "not available" state.
3. **Given** the backend cannot be reached at startup, **When** the app
   loads, **Then** it shows a clear, retryable error instead of an empty
   shell.

---

### User Story 7 - The existing page keeps working, unchanged (Priority: P1)

While the new app is being built, validated and adopted, the owner's current
page keeps working exactly as it does today, and stays the fallback.

**Why this priority**: The existing page is the owner's working tool and the
reference the new app is measured against. Parity cannot be judged, and the
owner cannot fall back, if it changes.

**Independent Test**: The complete pre-existing test suite passes unmodified,
and the owner completes one scan-and-add on the existing page after this
feature ships.

**Acceptance Scenarios**:

1. **Given** this feature has shipped, **When** the owner opens the existing
   page at its current address, **Then** it behaves as before in every
   section.
2. **Given** both the existing page and the new app are open, **When** the
   owner acts in one (adds a record, sends a chat message, starts a sync),
   **Then** the other reflects it on its next refresh — they are two views
   of the same single user's state, not two separate sessions.
3. **Given** the new app has not been built on this machine, **When** the
   server starts, **Then** the existing page and all of today's commands
   work as before, and the server says clearly that the new app is not
   available.

---

### Edge Cases

- **Two views, one state.** A scan started in the existing page supersedes
  one in flight in the new app, and the reverse; a chat turn in one makes the
  other busy; a sync started in one is "already running" in the other. These
  are today's single-user rules, unchanged.
- **Cross-section information.** The "sync in progress" indication on every
  section and the "snapshot out of date" banner in Chat need information that
  belongs to Collection. Sections must not reach into each other, so this
  information has to be offered as platform-level status.
- **A section's part of the app fails to load** (slow network, a deploy in
  between). The app shows a retryable error for that section and the other
  sections keep working.
- **The app was open while the server was upgraded.** The next action either
  works or produces a clear "reload to update" state; it never fails
  silently.
- **Server restart.** The chat transcript, pending plan and scan session
  start empty, as today; the new app must show that honestly rather than a
  remembered transcript.
- **The phone goes to sleep mid-identification or mid-sync.** On return, the
  app shows the current server-side state, not the state from before.
- **Large photo.** A photo over the upload limit is refused with a clear
  message before any identification work, as today.
- **A second device.** Opening the new app on a second phone or laptop shows
  the same single conversation and scan session, as today.
- **Unknown address inside the app.** A link to a section or screen that does
  not exist shows a "not found" state with a way back.
- **Unknown skip.** The recorded pre-existing behavior where skipping a scan
  the server never issued is accepted and journaled (029 finding b) is not
  changed by this feature in the existing endpoints; the new app must never
  send such a request.

## Requirements *(mandatory)*

### Functional Requirements

**Sectioned API**

- **FR-001**: The backend MUST publish its web capabilities as separate
  sections — Scan, Chat, Collection — each addressed under its own versioned
  namespace, and a platform area for what is shared by all sections.
- **FR-002**: Each section MUST have its own contract document and its own
  version number. Within a version, changes MUST be additive only; a breaking
  change MUST ship as a new version of that one section while the previous
  version keeps serving.
- **FR-003**: Sections MUST NOT depend on each other on the backend. An
  automated check MUST fail if one section's code references another's.
- **FR-004**: The sectioned API MUST expose the existing behavior and nothing
  more: every capability reachable through the existing endpoints MUST be
  reachable through the sectioned API with the same outcomes, the same
  refusals and the same safety gates, and no capability may exist only in the
  sectioned API — with the single exception of the platform area (FR-006,
  FR-007).
- **FR-005**: The write gates MUST hold on the sectioned API exactly as
  today: a record can be added only if the server offered it as a candidate
  in the current session; adding an already-owned record requires an explicit
  second confirmation enforced by the server; a folder move executes only
  after an explicit confirmation matching the pending plan; no request body
  can supply the content of a write.
- **FR-006**: The platform area MUST report the current user and the list of
  sections enabled for that user. In local mode it reports the implicit local
  user with Scan, Chat and Collection enabled.
- **FR-007**: The platform area MUST offer the app-wide status that more than
  one section needs — at minimum whether the local snapshot is current and
  whether a sync is running — so that no section has to consult another.
- **FR-008**: The sectioned API MUST be served for the calling user's own
  context, consistent with the tenancy seam of feature 029: it MUST NOT
  accept any input that selects a user, and 029's two-user isolation
  guarantees MUST hold for the sectioned API as they do for the existing
  endpoints.
- **FR-009**: The backend MUST publish a machine-readable description of the
  sectioned API, sufficient to generate the new app's request and response
  types from it.

**Existing surface, unchanged**

- **FR-010**: The existing page and every existing unversioned endpoint MUST
  remain available at their current addresses with unchanged behavior. Their
  retirement is a later feature.
- **FR-011**: All pre-existing tests MUST pass unmodified. Any change to a
  pre-existing test MUST be individually justified in the plan.
- **FR-012**: The existing page and the new app MUST operate on the same
  single user's state: one scan session, one conversation, one sync runner,
  one snapshot.
- **FR-013**: Every existing command, the container image's default
  behavior, and the server's startup checks and messages MUST keep working
  when the new app has not been built; the server MUST then state clearly
  that the new app is unavailable.

**New app: shell and structure**

- **FR-014**: The new app MUST be a separate component, `collection-web/`,
  built and tested independently of the backend. It MUST reach the backend
  only through the published sectioned API and platform area — never through
  the existing unversioned endpoints, backend code, or data files.
- **FR-015**: In local mode the backend MUST serve the built new app from the
  same origin as the API, at an address distinct from the existing page, so
  that a phone on the LAN needs one address and no cross-origin
  configuration. A developer MUST also be able to run the new app against a
  running backend without rebuilding it on every change.
- **FR-016**: The new app MUST be mobile-first: every flow in User Stories
  1–3 MUST be completable one-handed on a phone-sized screen, and the app
  MUST remain usable on a laptop.
- **FR-017**: Navigation MUST be driven by a section registry — one entry per
  section declaring its identity, label, address and required capability.
  Adding, removing or replacing a section MUST require one registry entry and
  that section's own folder, and no edit to other sections.
- **FR-018**: Sections of the new app MUST NOT import from each other; shared
  code lives in the platform layer. An automated check MUST fail on a
  cross-section import.
- **FR-019**: The new app MUST show only the sections the platform area
  reports as enabled for the current user, and MUST show a clear "not
  available" state for a direct address to a section that is not enabled.
- **FR-020**: Each section's code MUST be loaded when that section is first
  opened, so a failure or change in one section's code does not prevent the
  others from loading.
- **FR-021**: The new app's request and response types MUST be generated from
  the backend's published description (FR-009), and a contract change the app
  does not handle MUST fail the app's build.
- **FR-022**: The new app MUST render every Discogs link from a link field
  supplied by the backend. It MUST NOT construct a Discogs address from an
  identifier, and MUST NOT contain a hard-coded Discogs host.
- **FR-023**: The new app MUST NOT hold or receive any secret (Discogs token,
  LLM key, tracing key); none may appear in its built files or in any
  response it consumes.
- **FR-024**: Text returned by the backend — chat replies, record titles,
  error details — MUST be displayed as text, never interpreted as markup or
  executed.

**New app: home screen**

- **FR-025**: The new app MUST be addable to a phone's home screen with its
  own name and icon, and open from there into the app.
- **FR-026**: The app MUST keep no collection data for offline use. When the
  server is unreachable it MUST say so, and MUST NOT present remembered data
  as current. Only the app's own shell may be kept on the device.
- **FR-027**: The home-screen identity and the on-device app shell MUST be
  built complete in this feature, and validated as far as the plain-HTTP LAN
  allows: on the phone, adding to the home screen, opening from the icon and
  camera capture; on the development machine's own address and in automated
  checks, the on-device shell, the "cannot reach the server" state and the
  update behavior (FR-026, FR-028). Where a phone refuses the on-device shell
  on a plain-HTTP address, the app MUST work fully without it. Validation of
  the full installed experience on a phone is deferred to D4. This feature
  MUST NOT add local HTTPS or change 022's network stance.
- **FR-028**: After a new version of the app is published, the next open
  MUST deliver it without the owner clearing data by hand, and an app left
  open across a server upgrade MUST fail visibly ("reload to update"), never
  silently.

**Parity**

- **FR-029**: The Scan section MUST provide every capability of the existing
  Scan tab: camera capture through the phone's native camera; selected match
  with master identity and alternatives; release and master links;
  owner-invoked other pressings with honest counts and honest empty
  messages; manual search; duplicate state including "unknown" when the
  snapshot cannot tell; the double-confirmation add; per-card cancel; "none
  of these"; supersede of in-flight identification; the oversized-photo
  refusal; and clear error states when identification or Discogs fails.
- **FR-030**: The Chat section MUST provide every capability of the existing
  Chat tab: one shared conversation; transcript and pending card restored on
  reload; the busy refusal; replies in the language of the question; the
  folder-move confirmation card with confirm and cancel, cleared at tap
  time; plan expiry on a new message; per-record move outcomes; the
  out-of-date / missing snapshot banner with a sync action; typed error
  states that leave the conversation usable; and chat-initiated sync with an
  honest "started" / "already running" answer.
- **FR-031**: The Collection section MUST provide every capability of the
  existing Collection tab: snapshot state and counts (including "no snapshot
  yet"); the link to the collection on Discogs; starting a standard sync;
  live progress while it runs; every terminal state reported honestly
  (complete, partial, failed, changed mid-sync); and the "already running"
  refusal.
- **FR-032**: A sync in progress MUST be indicated on every section, and
  Scan and Chat MUST stay usable during it.
- **FR-033**: Outcomes MUST be identical whichever view is used: the same
  action through the new app and through the existing page MUST produce the
  same change on Discogs, the same snapshot effect and the same journal
  lines. The journal and snapshot formats MUST NOT change.
- **FR-034**: Parity is of capability and outcome, not of presentation. The
  new app MAY present the same information differently, but MUST NOT add a
  capability the existing page lacks, and MUST NOT weaken or reword away any
  honesty statement (unknown duplicate state, partial sync, "showing N of
  T", which kind of empty).

**Scope, governance and quality**

- **FR-035**: This feature MUST NOT add sign-in, user accounts, a database,
  a hosted run mode, Discogs OAuth, usage metering, or Account and Admin
  sections. The trusted-LAN, no-login posture of 022/028 applies unchanged
  to the new app and the sectioned API.
- **FR-036**: This feature MUST NOT change identification behavior, the
  vision prompt, the search ladder, the agent's tools or prompts, the sync,
  the evaluation harness, or the `etl/`, `agent/` and `frontend/`
  components.
- **FR-037**: The Constitution's component list (Principle VI) MUST be
  amended to include `collection-web/`, and the component boundary MUST be
  statically enforced as it is for the other components: the new app imports
  no backend code, and the backend does not depend on the new app's sources.
- **FR-038**: Any new configurable value MUST be settings-sourced with a
  documented default, and the defaults MUST reproduce today's behavior.
- **FR-039**: The sectioned API MUST have automated tests, with no live
  calls, covering each section's contract and the equivalence of outcomes
  with the existing endpoints for a complete scan, chat, plan and sync
  cycle. The new app MUST have its own automated checks (types, tests,
  structural guards) that run without a backend.
- **FR-040**: The container image and its packaging contract (027) MUST stay
  unchanged: the container keeps serving the existing page and every existing
  command, and does not serve the new app. Packaging the new app into the
  image is deferred to D4. 027's packaging guards MUST pass unmodified.
- **FR-041**: New contract documents MUST be published — one per section and
  one for the platform area — and the 028 web contract and 022 scan contract
  MUST be kept verbatim for the existing surface, with a recorded note that
  the sectioned contracts are their successors for new clients.

### Key Entities

- **Section**: A product area that evolves on its own (Scan, Chat,
  Collection). Has an identity, a version, a contract document, a backend
  part and a matching part in the new app.
- **Section contract**: The published description of one section's requests,
  responses, refusals and gates at one version. Additive-only within a
  version.
- **Platform status**: What the platform area reports — the current user, the
  sections enabled for them, and app-wide status (snapshot currency, sync in
  progress). The only information shared across sections.
- **Current user**: Who the app is acting for. In local mode, always the
  implicit local user of feature 029.
- **Capability**: A named permission to use a section. A section is shown
  only to a user who holds its capability.
- **Section registry entry**: The new app's declaration of one section —
  identity, label, icon, address, required capability, and where its code is
  loaded from.
- **App shell**: The part of the new app that is not a section — navigation,
  the app-wide sync indication, error and "not available" states, the
  home-screen identity.
- **Existing surface**: The current page and unversioned endpoints, kept
  unchanged and operating on the same state.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: The owner completes every item of 028's owner validation
  checklist — chat parity, write gate (cancel and confirm), add → sync →
  fresh with the mid-sync add, scan regression, sync single-occupancy, scan
  during sync, busy signal, plan expiry, reload — from the new app on a
  phone over the LAN, with the same outcomes recorded in 028. The container
  item is re-validated for the existing page only (FR-040).
- **SC-002**: All pre-existing tests (805 at 029's merge) pass with zero
  modifications, and the owner completes one scan-and-add on the existing
  page after this feature ships.
- **SC-003**: For one scripted full cycle (scan, add, chat turn, move plan
  confirmed, sync), the Discogs writes, the patched snapshot and the journal
  lines produced through the sectioned API are identical to those produced
  through the existing endpoints.
- **SC-004**: An audit finds zero capabilities of the existing page missing
  from the new app, and zero capabilities in the new app that the existing
  page lacks.
- **SC-005**: Seeded violations are each caught by an automated check: a
  backend section depending on another; an app section importing another; a
  contract change the app does not handle; a Discogs address built in the
  app; a secret in the built app.
- **SC-006**: Adding a second version of one section in a test leaves the
  responses of that section's first version and of every other section
  unchanged.
- **SC-007**: With one section reported as not enabled, the app's navigation
  omits it and a direct address to it shows "not available" — verified
  without changing any section's code.
- **SC-008**: On a phone, the owner goes from tapping the home-screen icon to
  a ready camera capture in under 5 seconds on the home LAN, and completes a
  scan-and-add with no more taps than the existing page needs.
- **SC-009**: With the server stopped, opening the app where the on-device
  shell is active (the development machine's own address) shows a "cannot
  reach the server" state within 10 seconds and shows no collection data; on
  a phone over the LAN, no collection data is ever shown without the server.
- **SC-010**: The two-user isolation suite of feature 029, extended to drive
  the sectioned API, shows zero cross-user reads or writes.
- **SC-011**: On a machine where the new app was never built, every existing
  command and the existing page work, and the server reports the new app as
  unavailable in one clear line.

## Assumptions

- This feature is roadmap item D2 of
  `docs/collection_agent_distribution_roadmap.md`. Identity, sessions, the
  database and the Account/Admin sections (D3), hosted deployment and TLS
  (D4), Discogs OAuth (D5), usage metering (D6) and retirement of the
  existing page are out of scope. The spec number 030 follows the
  repository's sequence.
- **Composition with feature 029.** D1 chose "one app instance per user
  context, built by the unchanged web app factory", which the roadmap's open
  question 7 flagged as harder to version by section. This spec fixes the
  outcome — the sectioned API is part of what each user context serves, the
  existing packages keep their contracts verbatim, and pre-existing tests
  pass unmodified — and leaves the mechanism to planning (for example,
  section routers composed over the per-context app, as 028 composed over
  022).
- **Sectioned payloads start from today's.** Version 1 of each section
  carries the same information as the corresponding existing endpoints.
  Whether the shapes are reused verbatim or tidied is a planning decision;
  either way the outcomes are equivalent (FR-004, FR-033) and nothing is
  added.
- **Platform status is the only new information.** The platform area
  (current user, enabled sections, app-wide status) is new surface, but it
  reports only facts the backend already knows; it adds no capability.
- **Local capabilities.** In local mode the implicit user has every section.
  Reporting a section as not enabled is exercised by automated tests only;
  no owner-facing switch is required in this feature.
- **The existing page stays the default.** The existing page keeps its
  current address and remains the documented default until a later feature
  retires it; the new app is served alongside it at its own address. The
  server's startup banner may additionally print the new app's address.
- **One user, one state.** Both views share the single implicit user's
  state; there is no per-device or per-view session. This is today's rule
  and what D3 will scope per signed-in user.
- **Chat stays non-streaming and plain text**, as in 028. Token streaming is
  a recorded backlog item that fits any time after this feature.
- **Recorded follow-ups stay out.** The "other pressings grouped by master"
  layout, the `date_added` recency gap, web `--full` sync, the 429 backoff
  escalation and the unknown-skip refusal are not part of parity and are not
  fixed here.
- **Interface language.** The new app's own labels use the same language as
  the existing page's; chat replies keep following the language of the
  question.
- **A build toolchain for the new app is a new prerequisite** on machines
  that build it. Machines that only run the existing commands are unaffected
  (FR-013).
- **Network posture.** The home LAN is trusted and serves plain HTTP with no
  login, as recorded in 022 and extended in 028. The new app and the
  sectioned API inherit that posture and its recorded risk unchanged; the
  full installed-app validation waits for D4's TLS (FR-027).
- **Scale.** One owner, a handful of devices, one process. No performance
  target beyond "at least as responsive as the existing page" (SC-008).
