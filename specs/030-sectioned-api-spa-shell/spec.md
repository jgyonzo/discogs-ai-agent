# Feature Specification: Sectioned API and conversation-first collection app

**Feature Branch**: `030-sectioned-api-spa-shell`
**Created**: 2026-12-05 (rewritten 2026-12-06 on the UX brief)
**Status**: Draft
**Input**: User description: "Specify roadmap item D2 of `docs/collection_agent_distribution_roadmap.md` using `docs/ux/collection_app_ux_brief_d2.md` as the UX input; the screens are in `docs/ux/screens/` and their sources in `docs/ux/reference/`. D2 = a sectioned, versioned HTTP API over the collection agent plus a new, independently built web app (`collection-web/`), local mode only, one user, installable to the home screen. The UX brief replaces the tabbed layout with direction B, 'everything is a conversation': one thread where the owner scans, asks and organizes; functional parity with today's tabbed page (028), not layout parity. No login, no database, no hosted deployment, no Discogs OAuth, no usage metering (D3–D6)."

## Context

The collection agent's web surface today is one hand-written page with three
tabs (Scan | Chat | Collection). It was built to be functional and to prove the
capabilities, not to be handed to other people. The owner wants to distribute
the app to a small group of trusted users
(`docs/collection_agent_distribution_roadmap.md`), and has stated that the
current experience cannot be the one they receive.

A UX design round (December 2026) explored three directions and chose
**direction B — everything is a conversation**
(`docs/ux/collection_app_ux_brief_d2.md`, screens B1–B12). The new app is a
single thread: the camera lives in the message field, a scan produces a match
card in the thread, several scans stack into one session card, questions get
answers with record rows, and a folder move is a plan the owner confirms.
Everything that is not conversation — sync, settings — sits behind the avatar.
The interface speaks Spanish, in the user's words, and never shows an internal
term.

This feature builds that app for the owner, in local mode, together with the
backend structure it needs:

- a **sectioned, versioned API**, so that Scan, Chat and Collection can change
  independently on the server even though the app shows them in one thread;
- a **new web app** as its own component, organized so the later roadmap
  items (sign-in D3, Discogs connection D5, usage and caps D6) have a place to
  attach;
- a small set of **additions to what the backend returns**, which the new
  experience needs and the tabbed page never had.

Unlike the first draft of this spec (2026-12-05), which asked for a copy of
the tabbed page, this feature is no longer invisible: the owner gets a
different, better way to do the same things. What must not change is what
those things *do* — the same writes to Discogs, the same safety gates, the
same journals — and the existing page, which stays untouched as the fallback.

**Deviation from the roadmap, recorded here.** Roadmap §3.8 and the D2
definition assume layout parity with the tabbed page and a section registry
that builds the navigation. Direction B has no tabs. Scan, Chat and Collection
remain independent sections in the code and in the API; the app composes them
into one thread. The parity required is functional. The roadmap is amended as
part of this feature (FR-048).

Terms used throughout:

- **Thread** — the single conversation surface of the new app (screen B1).
- **Match card** — the result of a scan shown in the thread: the suggested
  edition, a duplicate notice if any, and the ways forward (B2).
- **Scan session** — a run of consecutive scans, shown as one card that
  stacks what was added and counts what was skipped (B4).
- **Editions sheet** — the list of other editions of the same record, opened
  over the thread (B5).
- **Move plan** — a proposed folder move shown as a card; nothing moves until
  the owner confirms it (B3).
- **Account** — the screen behind the avatar (B7).
- **Section** — one area that must be able to evolve on its own: Scan, Chat,
  Collection. Sections are a boundary in the code and in the API, not screens.
- **Platform** — what is shared by all sections and belongs to none: who the
  current user is, which sections they may use, and app-wide status.
- **Existing page** — today's tabbed page and its unversioned endpoints.
- **Edition** — the user-facing word for one specific pressing of a record
  (never "release" or "pressing" in the interface).

## Clarifications

### Session 2026-12-05 (owner decisions on the first draft — still in force)

- **Home-screen install over the plain-HTTP LAN.** The app is built complete
  (home-screen identity and on-device app shell), validated on the phone as
  far as a plain-HTTP address allows, and on the development machine's own
  address for the rest. Full installed-experience validation waits for D4,
  where TLS exists. No local HTTPS is added.
- **Container packaging.** The container image stays as it is and serves the
  existing page only. Packaging the new app belongs to D4.
- Q: In version 1 of each section, are the existing response bodies kept or
  redesigned? → A: Kept. *Adjusted 2026-12-06:* the UX brief needs a few
  additions to what the backend returns, so the rule is now "every existing
  field keeps its meaning and value; additions are additive and limited to
  the ones this spec lists" (FR-004, FR-005).
- Q: Does the sectioned API copy the known defect where a skip for a scan the
  server never issued is accepted and journaled? → A: No. The sectioned Scan
  API refuses it and journals nothing; the existing endpoint is left as it
  is.

### Session 2026-12-06 (UX brief adopted)

- The owner paused the first draft because the tabbed experience is not the
  one to distribute, and supplied the UX brief as the input for D2. Direction
  B (one thread, no tabs) and the brief's twelve closed decisions are adopted
  as written; this spec does not reopen them.
- Q: The brief has the app offer to move the records just scanned, but a
  move plan today can only include records in the local copy of the
  collection, and scanned records are not in it until the next sync. How is
  the offer served? → A: The server builds the plan directly from the
  session's additions, with the same confirmation gate; no sync is required
  first (FR-027). The broader alternative — completing each added record in
  the local copy at add time, so the copy never goes out of date — is
  recorded as a candidate for a separate, later feature, not part of D2.
- Q: Does the edition detail (screen B5b) ship in D2? → A: No. In D2 the
  editions sheet works with thumbnails and each row links to the edition on
  Discogs. The detail is documented as a future improvement (it needs a new
  backend capability and one extra Discogs request per detail opened).
- Q: Is the scan folder editable from Account in D2? → A: No. D2 shows it
  read-only; editing arrives in D5 with the per-user Discogs connection.
- The brief's later-delivery screens (B8 waiting for approval, B9 first use,
  B10–B12 low balance and cap, the usage part of B7) are out of scope here.
  This feature only has to leave room for them.
- Reading the brief against the current behavior surfaced three points the
  brief does not settle; all three are resolved in this section (FR-020,
  FR-027, FR-036).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Scan a record and add it with one tap (Priority: P1)

The owner opens the app on their phone, taps the camera in the message field,
photographs a record, and sees a match card with the edition the app believes
it is. One tap adds it to their collection.

**Why this priority**: It is the most repeated action and the reason the app
is used on a phone. It exercises the thread, the camera, the match card and
the add gate end to end, and is useful on its own.

**Independent Test**: With only this story built, the owner adds one record
they do not own and one they already own, and both appear in their Discogs
collection and in the session journal.

**Acceptance Scenarios**:

1. **Given** the thread, **When** the owner taps the camera and takes a
   photo, **Then** the thread shows their photo and a line saying the photo
   is being read and Discogs searched, and then a match card with the
   suggested edition (title, year, country, format, label), a link to it on
   Discogs, and why it is the suggestion when the photo supports it.
2. **Given** a match card for a record the owner does not have, **When** they
   tap "Agregar a mi colección", **Then** the record is added with that
   single tap.
3. **Given** a match card for a record the owner already has, **When** the
   card appears, **Then** it says so before any decision ("Ya la tenés · 1
   copia") and the button reads "Agregar otra copia"; one tap on it adds the
   extra copy.
4. **Given** the app cannot tell whether the record is already owned,
   **When** the card appears, **Then** it says that honestly instead of
   implying the record is new.
5. **Given** the server reports a duplicate the card had not shown, **When**
   the owner taps add, **Then** nothing is added, the duplicate notice
   appears, and a second, explicit tap is required.
6. **Given** a successful add, **When** the owner looks at the header,
   **Then** it shows that there are additions not yet synced.

---

### User Story 2 - Scan a stack of records in one session (Priority: P1)

The owner goes through a pile of records. After the first add, the message
field is replaced by two buttons — "Escanear el siguiente" and "Terminar" —
and every result stacks into one session card instead of filling the thread.

**Why this priority**: Adding a batch is the real use of scanning. One
message per record made a batch of thirty unreadable; the session card is the
design's answer and changes how the whole scan flow reads.

**Independent Test**: The owner scans five records in a row, adds four and
leaves one, and sees one session card with four added and one skipped; the
journal and Discogs agree.

**Acceptance Scenarios**:

1. **Given** no session is open, **When** the owner adds the first record,
   **Then** a scan session starts by itself and the message field is replaced
   by "Escanear el siguiente" and "Terminar".
2. **Given** an open session, **When** each scan is resolved, **Then** added
   records stack in the same card with a check mark and skipped ones are
   counted; the card's summary ("4 agregados · 1 salteado") is always
   correct.
3. **Given** an unresolved match card in a session, **When** the owner taps
   "Escanear el siguiente", **Then** that record is counted as skipped and
   nothing is written to Discogs for it.
4. **Given** a photo that was not recognized during a session, **When** the
   result arrives, **Then** it appears as a row in the card with a way to
   retry and a hint of what to photograph.
5. **Given** an open session, **When** the owner wants to ask a question,
   **Then** they finish the session first; scanning and asking do not mix
   inside a session.
6. **Given** an open session, **When** the owner taps "Terminar", **Then**
   the card closes with its final summary, the message field returns, and
   the app says how many records were added.
7. **Given** a finished session, **When** the owner scans again later,
   **Then** a new session card starts; the finished one stays as it was.

---

### User Story 3 - "No es este": find the record another way (Priority: P1)

When the suggestion is wrong, or the photo was not recognized, the app does
not leave the owner at a dead end: it asks "¿Cómo lo buscamos?" and offers
three ways forward.

**Why this priority**: Identification misses are common (the measured rate is
well below 100%), so the recovery path is part of the core flow, not an edge
case.

**Independent Test**: From a wrong suggestion, the owner reaches an outcome
through each of the three options.

**Acceptance Scenarios**:

1. **Given** a match card, **When** the owner taps "No es este", **Then** the
   app offers: take another photo (the main option, with a hint of what to
   photograph — back cover, label, barcode), type artist and title, or leave
   this record for later.
2. **Given** a photo the app could not recognize, **When** the result
   arrives, **Then** the app says so in plain words ("No pude reconocer este
   disco") and offers the same three options.
3. **Given** the owner chose to type, **When** they enter artist and title,
   **Then** matching editions are shown and can be added through the same
   gate, without the photo being read again.
4. **Given** the owner chose to leave it for later, **When** a session is
   open, **Then** the record is counted as skipped.

---

### User Story 4 - Choose a different edition (Priority: P2)

The suggested edition is the right album but not the copy in the owner's
hand. They open "Otras ediciones", compare the editions by what actually
differs, and add the right one.

**Why this priority**: "Right album, wrong pressing" is a measured miss
class. The capability already exists; the design makes the comparison
readable. The scan flow works without it.

**Independent Test**: From a match card, the owner opens the editions sheet,
picks an edition other than the suggested one and adds it.

**Acceptance Scenarios**:

1. **Given** a match card whose record has other editions, **When** the owner
   taps "Otras ediciones", **Then** a sheet opens over the thread listing
   editions with a thumbnail and only what distinguishes them (year, country,
   label, format), with an honest "showing N of T" when not all are shown.
2. **Given** the sheet, **When** an edition matches what the photo let the
   app read (catalog number, label), **Then** the sheet says so; the
   suggested edition says why it is suggested.
3. **Given** the sheet, **When** the owner selects an edition and adds it,
   **Then** that edition — not the suggested one — is added, through the same
   gate, including the duplicate notice.
4. **Given** there are no other editions to show, **When** the owner asks for
   them, **Then** the app says which kind of empty it is (all already shown,
   or none found).

---

### User Story 5 - Ask about the collection and get answers with the records (Priority: P1)

The owner types a question, or picks a suggestion, and the answer arrives in
the thread. When the answer is a set of records, they are shown as rows — not
a paragraph — and the answer says which criterion it used.

**Why this priority**: Chat is half of the product and the surface everything
else lives in. Structured answers are the most visible improvement over the
current page.

**Independent Test**: The owner asks which records match some criterion and
receives rows with title, year and folder, each linking to the record on
Discogs, plus a sentence stating the criterion.

**Acceptance Scenarios**:

1. **Given** an empty thread, **When** the app opens, **Then** it greets the
   owner and offers a few starting suggestions, including scanning a record.
2. **Given** a synced collection, **When** the owner asks a question whose
   answer is a set of records, **Then** the answer shows them as rows (title,
   year, folder, cover when available, link to Discogs) and states the
   criterion used.
3. **Given** the owner asks for something to listen to, **When** the agent
   produces play links, **Then** the answer shows a playlist card with its
   name, how many records and videos it covers, a button to play it, and an
   honest note of what was left out and why.
4. **Given** an answer, **When** it is shown, **Then** up to two follow-up
   suggestions are offered below it.
5. **Given** a question in another language, **When** the agent answers,
   **Then** the reply follows the language of the question, as today.
6. **Given** an answer the agent gave without structured content, **When** it
   is shown, **Then** it appears as plain text, as today.
7. **Given** a turn is in flight, **When** a second message arrives (for
   example from a second device), **Then** it is refused with a clear "busy"
   message and the conversation is not corrupted.

---

### User Story 6 - Move records between folders, never without confirming (Priority: P1)

The owner asks to move records to a folder. The app shows a plan — how many
records and where — and nothing changes on Discogs until they tap the button
that names the move.

**Why this priority**: Moves are the second write path. Its confirmation gate
is a safety property that must survive the redesign intact.

**Independent Test**: The owner requests a move, cancels it (Discogs
unchanged), requests it again and confirms (records move; the collection
still reads as up to date).

**Acceptance Scenarios**:

1. **Given** the owner asked to move records, **When** the plan is proposed,
   **Then** a card shows what moves and where, with "Mover N discos" (the
   real count) and "Cancelar", and nothing has been written.
2. **Given** a plan card, **When** the owner cancels, **Then** the card is
   cleared and Discogs is unchanged.
3. **Given** a plan card, **When** the owner confirms, **Then** the result
   says how many were moved out of how many and lists them, and the local
   copy of the collection stays current.
4. **Given** some moves failed, **When** the result is shown, **Then** it
   says how many succeeded, which ones failed and why.
5. **Given** a plan card, **When** the owner sends another message instead,
   **Then** the plan is voided and a later confirm of the old card is
   refused.
6. **Given** a plan card is showing, **When** the owner reloads the app,
   **Then** the conversation and the pending card reappear.

---

### User Story 7 - Know the state of the collection, and sync (Priority: P1)

The thread's header always says how many records the collection has and how
current the local copy is, in the owner's words. Syncing is one tap behind
the avatar — or a request in the thread — and the app stays usable while it
runs.

**Why this priority**: Answers are only as good as the local copy. Without
status and sync the owner cannot trust or refresh what the thread says.

**Independent Test**: After adding a record, the header shows there is
something to sync; the owner syncs, keeps using the thread meanwhile, and the
header returns to "al día".

**Acceptance Scenarios**:

1. **Given** a current local copy, **When** the owner looks at the header,
   **Then** it says how many records there are and how long ago it was
   brought up to date ("402 discos · al día hace 2 h").
2. **Given** additions since the last sync, **When** the owner looks at the
   header, **Then** it says there are additions not yet synced, with the
   count when it is known.
3. **Given** the owner starts a sync (from Account, or by asking in the
   thread), **When** it runs, **Then** the header shows progress
   ("Sincronizando · 120 de 403") and scanning and asking keep working.
4. **Given** a sync is running, **When** another is requested, **Then** it is
   refused with a clear "ya hay una en curso" and no second run starts.
5. **Given** a sync ended incomplete or failed, **When** it ends, **Then**
   the thread says where it stopped, in plain words, and offers "Retomar".
6. **Given** a record was added while a sync was running, **When** the sync
   ends, **Then** the app never claims the collection is current, and a
   follow-up sync brings it up to date.
7. **Given** there is no local copy yet, **When** the app opens, **Then** the
   thread says so and offers to sync, and questions about the collection are
   answered honestly rather than guessed.
8. **Given** the owner opens Account, **When** it loads, **Then** it shows
   the connected Discogs user, the state of the collection, a sync action,
   the folder scanned records go to, and a link to the collection on Discogs
   — and nothing about usage, sign-in or account deletion.

---

### User Story 8 - Every error says what happened and what to do (Priority: P2)

When something fails — no connection, Discogs unavailable, the photo too
large — the app says so where it happened, in plain words, with a way out.

**Why this priority**: Other people will use this app without the owner next
to them. Errors that show codes or leave no exit are the difference between a
tool and a product; the flows work without this polish.

**Independent Test**: With the network cut, a message is marked as not sent
and can be retried from the same message once the network is back.

**Acceptance Scenarios**:

1. **Given** the network is unavailable, **When** the owner sends a message,
   **Then** the message stays in the thread, dimmed, marked "No se envió: sin
   conexión", with "Reintentar" on that same message.
2. **Given** a chat turn failed on the server, **When** the error is shown,
   **Then** it says what happened in plain words and the next message works.
3. **Given** identification or Discogs failed during a scan, **When** the
   error is shown, **Then** the owner can retry or search by name, and an
   open session is not lost.
4. **Given** a photo over the size limit, **When** it is chosen, **Then** it
   is refused with a clear message before any identification work.
5. **Given** any error, **When** it is shown, **Then** it contains no error
   code and no internal term.

---

### User Story 9 - The app lives on the phone's home screen (Priority: P2)

The owner adds the app to their phone's home screen and opens it from there
like any other app, straight into the thread.

**Why this priority**: The roadmap's target is a friend using it from their
phone without a terminal. The thread delivers its value in a browser tab
without this.

**Independent Test**: On a phone, the owner adds the app to the home screen,
opens it from the icon, and completes one scan.

**Acceptance Scenarios**:

1. **Given** the app open in the phone's browser, **When** the owner adds it
   to the home screen, **Then** it appears with its own name and icon.
2. **Given** the app was opened from the home screen, **When** the owner taps
   the camera, **Then** the phone's native camera opens.
3. **Given** the server is unreachable, **When** the owner opens the app,
   **Then** it says it cannot reach the server and shows no collection data
   as if it were current.
4. **Given** a new version of the app was published, **When** the owner next
   opens it, **Then** they get the new version without clearing data by hand.

*(Over the home LAN's plain-HTTP address, scenarios 1 and 2 are validated on
the phone as far as the phone allows; scenarios 3 and 4 depend on the
on-device shell and are verified on the development machine and by automated
checks — see FR-043.)*

---

### User Story 10 - Sections change independently, and are enabled per user (Priority: P2)

A future maintainer reworks how scanning looks or how chat answers, and ships
it without breaking the rest — even though everything appears in one thread.
And the backend decides which sections each user may use.

**Why this priority**: This is the structural reason the roadmap defines D2.
It is proven by guards and tests, not by something the owner does on a phone.

**Independent Test**: Automated checks fail when one section reaches into
another, on the backend and in the app; and with a section reported as not
enabled, its entry points disappear from the thread and the server refuses
its requests.

**Acceptance Scenarios**:

1. **Given** the sectioned API, **When** a second version of one section is
   introduced in a test, **Then** the first version of that section and every
   other section keep answering unchanged.
2. **Given** the backend's or the app's section code, **When** one section is
   made to depend on another, **Then** an automated check fails.
3. **Given** a backend contract changes in a way the app does not handle,
   **When** the app is built, **Then** the build fails rather than the app
   failing on a phone.
4. **Given** local mode, **When** the app starts, **Then** the platform
   reports the owner as the current user with every section enabled.
5. **Given** a user for whom Scan is not enabled, **When** the app starts,
   **Then** the camera and every scan entry point are absent, the rest of the
   thread works, and a direct request to the Scan section is refused by the
   server.

---

### User Story 11 - The existing page keeps working, unchanged (Priority: P1)

While the new app is built, validated and adopted, the owner's current page
keeps working exactly as today and stays the fallback.

**Why this priority**: It is the owner's working tool and the reference for
"does the same thing".

**Independent Test**: The complete pre-existing test suite passes unmodified,
and the owner completes one scan-and-add on the existing page after this
feature ships.

**Acceptance Scenarios**:

1. **Given** this feature has shipped, **When** the owner opens the existing
   page at its current address, **Then** it behaves as before in every tab.
2. **Given** both the existing page and the new app are open, **When** the
   owner acts in one, **Then** the other reflects it on its next refresh —
   two views of one user's state, not two sessions.
3. **Given** the new app has not been built on this machine, **When** the
   server starts, **Then** everything that exists today works as before and
   the server says clearly that the new app is not available.

---

### Edge Cases

- **Reload in the middle of things.** The conversation and a pending move
  plan come back from the server, as today. A scan session's grouping lives
  in the app; what the thread shows of an open or finished session after a
  reload is defined in FR-019.
- **A second device.** The conversation is shared (one user, one
  conversation); the grouping of a scan session is local to the device that
  ran it. A scan started on one device supersedes one in flight on the other,
  as today.
- **Typing while a match card is open.** The message field then searches by
  artist and title and says so in its placeholder; it does not send a chat
  message.
- **A match the server no longer accepts.** If a card's scan was superseded
  (another device, a server restart), tapping add says the result expired and
  offers to scan again; nothing is written.
- **Server restart.** The conversation, a pending plan and the scan session
  start empty, as today. The app shows that honestly rather than a remembered
  thread.
- **Stale structured answers.** Record rows in an old answer reflect the
  collection when the answer was given; they are not live.
- **An answer with many records.** Long lists stay readable: the answer says
  how many there are and shows them without breaking the thread.
- **Keyboard open, long thread.** The message field, the two session buttons
  and the newest content stay reachable on a phone with the keyboard open and
  after many messages.
- **A section's part of the app fails to load.** The thread says that part is
  unavailable, offers a retry, and the rest keeps working.
- **App left open across a server upgrade.** The next action works or
  produces a clear "recargá para actualizar" state; it never fails silently.
- **Phone asleep mid-identification or mid-sync.** On return, the app shows
  the current server-side state.
- **Folder names.** Discogs' default folder is shown as "Sin categoría"; the
  owner's own folder names are shown as they are.
- **Untrusted text.** Record titles, folder names and agent replies are shown
  as text and never interpreted.

## Requirements *(mandatory)*

### Functional Requirements

**Sectioned API**

- **FR-001**: The backend MUST publish its web capabilities as separate
  sections — Scan, Chat, Collection — each under its own versioned namespace,
  plus a platform area for what is shared by all sections.
- **FR-002**: Each section MUST have its own contract document and version.
  Within a version, changes MUST be additive only; a breaking change MUST
  ship as a new version of that one section while the previous keeps serving.
- **FR-003**: Sections MUST NOT depend on each other on the backend; an
  automated check MUST fail if one section's code references another's.
- **FR-004**: Every capability reachable through the existing endpoints MUST
  be reachable through the sectioned API with the same outcomes, the same
  refusals and the same safety gates. For those capabilities, every field the
  existing response carries MUST be present in version 1 with the same
  meaning and value.
- **FR-005**: What the sectioned API returns beyond the existing responses
  MUST be limited to the additions this spec lists — structured answer
  content (FR-029 to FR-031), the count of additions not yet synced (FR-033),
  the plan to move just-scanned records and the live folder list it needs
  (FR-027, FR-036) — plus the platform area. Each addition MUST be additive and recorded in the
  section's contract.
- **FR-006**: The sectioned Scan API MUST refuse a skip for a scan the server
  did not issue in the current session, with a clear error, and MUST write no
  journal line for it. The existing skip endpoint keeps its current behavior.
- **FR-007**: The write gates MUST hold on the sectioned API exactly as
  today: a record can be added only if the server offered it as a candidate
  in the current session; adding an already-owned record requires a
  duplicate confirmation enforced by the server; a folder move executes only
  after an explicit confirmation matching the pending plan; no request body
  can supply the content of a write.
- **FR-008**: The platform area MUST report the current user and the sections
  enabled for that user. In local mode it reports the implicit local user
  with Scan, Chat and Collection enabled.
- **FR-009**: The platform area MUST offer the app-wide status that more than
  one section needs — at minimum the state of the local copy of the
  collection and whether a sync is running — so no section consults another.
- **FR-010**: The server MUST refuse requests to the sectioned API of a
  section that is not enabled for the calling user, with a clear error.
  Hiding a section in the app is not sufficient. The existing unversioned
  endpoints are not gated (they stay unchanged, FR-047, and exist only in
  local mode, where every section is enabled).
- **FR-011**: The sectioned API MUST be served for the calling user's own
  context, consistent with feature 029: it MUST NOT accept any input that
  selects a user, and 029's two-user isolation guarantees MUST hold for it.
- **FR-012**: The backend MUST publish a machine-readable description of the
  sectioned API, sufficient to generate the app's request and response types.

**The thread**

- **FR-013**: The new app MUST present one conversation surface where the
  owner scans, asks, moves and syncs. It MUST NOT have tabs or a section
  menu. What is not conversation lives behind the avatar (FR-035).
- **FR-014**: The camera MUST be the primary action, in the message field,
  one tap away at any moment the thread is in its normal state. It MUST use
  the phone's native camera capture.
- **FR-015**: An empty thread MUST greet the owner and offer starting
  suggestions, including scanning a record. After an answer, the app MUST
  offer up to two follow-up suggestions. In this feature the suggestions MAY
  be a fixed set chosen by the kind of answer (after a list of records, an
  offer to move them or to play them; after a playlist, none); they MUST NOT offer anything the app cannot do.

**Scanning**

- **FR-016**: A scan MUST show the owner's photo, a progress line, and then a
  match card with the suggested edition — title, year, country, format,
  label — a link to it on Discogs, a way to see other editions (with their
  number once it is known — learning it costs a Discogs request, made only
  when the owner asks), and three ways forward: add, other editions, "No es
  este".
- **FR-017**: The match card MUST say why the edition is suggested when the
  photo supports it (for example, the catalog number or label read from the
  photo matches the edition). The statement MUST be derived from what the
  backend reports was read from the photo; the app MUST NOT claim a match it
  cannot show.
- **FR-018**: Adding MUST take one deliberate tap on a button that names the
  action. When the card already showed that the record is owned, with its
  copy count, the tap on "Agregar otra copia" is the explicit duplicate
  confirmation. When the server reports a duplicate the card had not shown,
  the app MUST show the notice and require a further explicit tap; it MUST
  NOT confirm a duplicate on the owner's behalf. When ownership cannot be
  determined, the card MUST say so.
- **FR-019**: Consecutive scans MUST be grouped into a scan session: it
  starts by itself with the first add; while it is open the message field is
  replaced by "Escanear el siguiente" and "Terminar"; added records stack in
  one card and skipped ones are counted; moving on with an unresolved match
  counts it as skipped; a later scan starts a new card. The server MUST keep
  journaling each scan as today — the grouping adds no server-side record.
  After a reload, the app MUST still show the current server session's added
  records as a session card; it MAY lose the position of older session cards
  among the messages.
- **FR-020**: Editions: the owner MUST be able to open the other editions of
  the suggested record in a sheet over the thread, see each with a thumbnail
  and only what distinguishes it, see which data matches the photo, see an
  honest "showing N of T", get an honest message when there is nothing more
  to show, and add any listed edition through the same gate. Each row MUST link to that edition's page on Discogs. The edition detail of
  screen B5b (the owner's photo beside Discogs' photos, barcode and runout,
  each marked as matching the photo or not) is NOT part of this feature; it
  is recorded as a future improvement, and the sheet MUST NOT show a control
  that leads to it.
- **FR-021**: "No es este" and an unrecognized photo MUST lead to "¿Cómo lo
  buscamos?" with three options: take another photo (primary, with a hint of
  what to photograph), type artist and title (a search that does not read a
  photo), and leave the record for later (counted as skipped in a session).
- **FR-022**: While the "¿Cómo lo buscamos?" card is open, text typed in the
  message field MUST be treated as a search by artist and title, and the
  field MUST say so. While a suggested match is showing, typed text is still
  a chat message and the suggestion stays usable. *(Amended 2026-12-07,
  owner replay 4: the original rule also covered a showing match, and a
  question typed there was run as a record search that replaced the
  suggestion.)*
- **FR-023**: Starting a new scan MUST supersede an identification still in
  flight, and a late result MUST never be shown, as today.
- **FR-024**: After an add the owner MUST be back in the conversation: the
  message field and the camera stay as they are, and the next record is
  scanned with the camera. Consecutive adds stack in ONE card; sending a
  chat message closes that card where it is and the next add starts a new
  one. The card itself offers to move what it holds to a folder.
  *(Amended 2026-12-07, owner replay 6. Originally: the message field was
  replaced by "Escanear el siguiente" / "Terminar" for the whole session,
  no chat inside it, and "Terminar" produced a card asking whether to move
  the records. On the phone that read as being held in a mode after a
  single record.)*

**Asking and moving**

- **FR-025**: The owner MUST be able to ask in free text or by tapping a
  suggestion. There is one shared conversation; a message sent while a turn
  is in flight MUST be refused with a clear busy message; the conversation
  and a pending plan MUST reappear after a reload; a failed turn MUST leave
  the conversation usable.
- **FR-026**: A request to move records MUST never execute directly. The app
  MUST show a move plan with the real count and the destination, a button
  that names the move ("Mover N discos") and "Cancelar". Confirming shows how
  many moved out of how many, and for any failure, which record and why.
  Cancelling, sending another message, or a restart MUST void the plan, and a
  stale card MUST be refused.
- **FR-027**: When a scan session ends, the app MUST say how many records
  were added and offer to move them to a folder. Accepting MUST produce a
  move plan built by the server from the records added in that session —
  from the server's own record of those additions, never from anything the
  request supplies — without requiring a sync first. The plan MUST show the
  real count and the destination, validate the destination against Discogs
  live, and go through the same confirmation gate as any move plan (FR-026):
  nothing moves until the owner confirms, and cancelling leaves everything as
  it was. Which section owns this capability, without making sections depend
  on each other, is a planning decision.
- **FR-028**: The owner MUST be able to start a sync by asking in the thread,
  with an honest "started" or "already running" answer, as today.

**Answers with structure**

- **FR-029**: When an answer is about a set of records, the Chat section MUST
  return, besides the text, structured content the app renders as rows: for
  each record its title, year, folder, a link to its page on Discogs, and a
  cover image when one is available. The answer MUST state the criterion
  used.
- **FR-030**: When an answer contains play links, the Chat section MUST
  return structured content the app renders as a playlist card: a name, how
  many records and videos it covers, the link to play it, and what was left
  out and why.
- **FR-031**: Structured content MUST be built from what the agent's tools
  returned. Identifiers, links, counts and names in it MUST NOT be authored
  by the language model, and the app MUST render links only from fields the
  backend supplied. The text reply MUST always be present, so an answer
  without structured content, and the existing page, read as today.

**Collection status, sync and Account**

- **FR-032**: The thread's header MUST always show how many records the
  collection has and the state of the local copy, in user language. Every
  state the backend can report MUST have a wording and none may be shown as
  a raw value: current, additions not yet synced, incomplete, a change
  landed mid-sync, no local copy yet, syncing with progress, and failed.
- **FR-033**: When there are additions not yet synced, the header MUST say
  how many when the backend can count them, and otherwise say there are
  changes to sync without a number. The Collection section MUST provide the
  count when it is known.
- **FR-034**: A sync MUST be startable from Account and from the thread;
  while it runs, the header shows progress and scanning and asking stay
  usable; a second request is refused clearly; every way a sync can end MUST
  be reported honestly, and an incomplete or failed sync MUST offer
  "Retomar" in the thread.
- **FR-035**: Account, behind the avatar, MUST show in this feature: the
  connected Discogs user, the state of the collection with the sync action,
  the folder scanned records go to, and a link to the collection on Discogs.
  It MUST NOT show usage, balance, sign-in, sign-out, disconnecting Discogs
  or account deletion, and MUST NOT show placeholders for them.
- **FR-036**: Account MUST show the folder scanned records go to, by its
  name, read-only. Changing it from the app is NOT part of this feature (it
  arrives with the per-user Discogs connection, D5); the value keeps coming
  from configuration as today, and Account MUST NOT show a control that
  suggests it can be edited.

**Errors, language and touch**

- **FR-037**: Every error MUST say what happened and what the owner can do,
  where it happened. A message that could not be sent MUST stay in the
  thread, marked as not sent, with a retry on the same message. No error
  code or internal term may be shown.
- **FR-038**: The interface MUST be in Spanish (rioplatense, informal
  address) and use the brief's vocabulary — "edición", "disco", "colección",
  "carpeta", "Sin categoría", "Sincronizar", "No es este", "Mover N discos" —
  and MUST NOT show any internal term (snapshot, stale, no_match, release,
  pressing, error codes). Agent replies keep following the language of the
  question. Interface texts MUST be kept in one place so another language can
  be added without mixing texts.
- **FR-039**: Every button MUST name the action it performs and, where it
  applies, the amount. Every touch control MUST be at least 44 px in both
  dimensions. Every flow MUST be completable one-handed on a phone-sized
  screen, with the keyboard open and with a long thread; the app MUST remain
  usable on a laptop.
- **FR-040**: No write to Discogs may happen without an explicit tap on a
  button that names it.
- **FR-041**: The visual style of the screens (colors, typefaces) is
  provisional. The app MUST keep its visual values in one place so a design
  system can replace them later without touching the sections.

**The app as a component**

- **FR-042**: The new app MUST be a separate component, `collection-web/`,
  built and tested independently of the backend. It MUST reach the backend
  only through the sectioned API and the platform area — never through the
  existing unversioned endpoints, backend code or data files. Its request
  and response types MUST be generated from the backend's published
  description, and a contract change it does not handle MUST fail its build.
- **FR-043**: The app MUST be addable to a phone's home screen with its own
  name and icon and open from there into the thread. It MUST keep no
  collection data for offline use; when the server is unreachable it says so.
  After a new version is published, the next open delivers it. These are
  validated on the phone as far as the plain-HTTP LAN allows and on the
  development machine's own address for the rest; where a phone refuses the
  on-device shell on a plain-HTTP address the app MUST work fully without it.
  This feature MUST NOT add local HTTPS.
- **FR-044**: The app's code MUST stay split by section — Scan, Chat,
  Collection — with a shared platform layer and a thread that composes them.
  Sections MUST NOT import from each other; an automated check MUST fail on a
  cross-section import. A section registry MUST declare, for each section,
  what it contributes to the thread and which capability it requires; a
  section the platform reports as not enabled contributes nothing, and the
  rest of the thread works without it.
- **FR-045**: The app MUST leave room for the later designs without
  restructuring: a screen shown instead of the thread (waiting for approval,
  B8), cards placed in the thread by the platform rather than by a section
  (first use B9, low balance B10–B12), an indicator on the avatar, and
  further blocks in Account. None of these is built here.
- **FR-046**: The app MUST NOT hold or receive any secret, MUST render every
  Discogs link from a field the backend supplied, and MUST display
  backend-supplied text as text, never as markup.

**Existing surface, scope and governance**

- **FR-047**: The existing page and every existing unversioned endpoint MUST
  remain at their current addresses with unchanged behavior and unchanged
  responses; all pre-existing tests MUST pass unmodified; the existing page
  and the new app operate on the same single user's state; every existing
  command, the container image and its packaging contract stay unchanged,
  and the server MUST work — saying the new app is unavailable — when the app
  was never built.
- **FR-048**: The roadmap MUST be amended to record the deviation: functional
  parity instead of layout parity, no tabs, and the section registry's role
  when it does not build a navigation. The Constitution's component list
  (Principle VI) MUST be amended to include `collection-web/`, with the
  boundary statically enforced as for the other components.
- **FR-049**: This feature MUST NOT add sign-in, user accounts, a database, a
  hosted run mode, Discogs OAuth, usage metering or caps, an admin screen, or
  in-app browsing of the collection. The trusted-LAN, no-login posture
  applies unchanged to the new app and the sectioned API.
- **FR-050**: This feature MUST NOT change how records are identified, the
  vision prompt, the search ladder, the evaluation harness, the journal
  format, or the `etl/`, `agent/` and `frontend/` components. The sync and
  the local copy's format change in exactly one way: each record gains an
  optional cover-thumbnail address taken from data the sync already fetches
  (no extra Discogs request; older local copies stay valid). Changes to the
  agent are limited to what structured answers and the scanned-records move
  plan need (FR-027, FR-029 to FR-031); turns sent through the existing
  endpoints MUST get the same replies as today.
- **FR-051**: Any new configurable value MUST be settings-sourced with a
  documented default that reproduces today's behavior.
- **FR-052**: The sectioned API MUST have automated tests with no live calls,
  covering each section's contract, the equivalence of outcomes with the
  existing endpoints over a full scan, chat, plan and sync cycle, and each
  addition. The app MUST have its own automated checks — types, behavior of
  the thread's states, structural guards, and a check that no banned internal
  term appears in its interface texts — that run without a backend.
- **FR-053**: The owner validation list of feature 028 MUST be adapted to the
  thread and published with this feature: the ten journeys of the UX brief,
  plus 028's safety checks that the journeys do not cover (busy refusal, plan
  expiry, sync single-occupancy, an add landing mid-sync, reload).
- **FR-054**: New contract documents MUST be published — one per section and
  one for the platform area — and the existing web and scan contracts MUST be
  kept verbatim for the existing surface, with a recorded note that the
  sectioned contracts are their successors for new clients.

### Key Entities

- **Section**: An area that evolves on its own (Scan, Chat, Collection). Has
  a version, a contract, a backend part and a matching part in the app.
- **Platform status**: The current user, the sections enabled for them, and
  app-wide status (state of the local copy, sync in progress).
- **Capability**: A named permission to use a section, enforced by the
  server and reflected by the app.
- **Thread**: The ordered list of what happened — messages, match cards,
  session cards, answers, plans, results, status lines.
- **Match**: The outcome of one scan — the suggested edition, what was read
  from the photo, ownership (owned with count, not owned, unknown), and the
  number of other editions.
- **Edition**: One specific pressing of a record, with what distinguishes it
  (year, country, label, format, catalog number) and whether those match the
  photo.
- **Scan session (as shown)**: A run of consecutive scans on one device —
  added records, a skipped count, open or finished. Presentation only; the
  server's per-scan journal is the record of truth.
- **Structured answer content**: Blocks attached to an agent reply — a list
  of records, or a playlist — built from tool results.
- **Move plan**: A proposed set of moves to one folder, pending until
  confirmed, then a per-record result.
- **Collection state (as shown)**: The user-language reading of the local
  copy — record count, how current, additions pending, sync progress.
- **Section registry entry**: The app's declaration of one section — what it
  contributes to the thread and the capability it requires.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: From a phone on the home LAN, in local mode, the owner
  completes the ten journeys of the UX brief without seeing an internal term
  and without reaching a dead end: (1) scan a record they do not have and add
  it with one tap after the photo; (2) scan one they have, see the duplicate
  notice before deciding, and add another copy with one tap; (3) open other
  editions, tell them apart by what differs, and add one that is not the
  suggestion; (4) from "No es este", reach an outcome through each of the
  three options; (5) scan five records in a row into one session card with a
  correct added/skipped count; (6) finish the session and see how many were
  added, accept moving them, see a plan with the real count, with nothing
  moved until confirming; (7) cancel a plan and
  verify nothing moved; (8) ask about the collection and receive records as
  rows with their folder and the criterion used; (9) see in the header how
  many records there are and whether there are additions to sync, sync, and
  keep using the app meanwhile; (10) with the network cut, see a message
  marked as not sent and retry it from the same message.
- **SC-002**: The safety checks carried over from 028 pass from the new app:
  a second message during a turn is refused and the conversation survives; a
  plan is voided by a new message and a stale card is refused; a second sync
  is refused while one runs; a record added mid-sync never yields "al día"
  until a follow-up sync; a reload restores the conversation and a pending
  plan.
- **SC-003**: Adding a record the owner does not have takes one tap after
  the match card appears (two on the existing page), and no write to Discogs
  in any flow happens without a tap on a button naming it.
- **SC-004**: All pre-existing tests (805 at 029's merge) pass with zero
  modifications, the existing endpoints' responses are unchanged, and the
  owner completes one scan-and-add on the existing page after this feature
  ships.
- **SC-005**: For one scripted full cycle (scan, add, chat turn, move plan
  confirmed, sync) including its refusals, the Discogs writes, the patched
  local copy and the journal lines produced through the sectioned API are
  identical to those produced through the existing endpoints, and every field
  of the existing responses appears unchanged in the sectioned ones.
- **SC-006**: In an audit of structured answers over a set of scripted
  questions, 100% of the identifiers, links and counts shown in rows and
  playlist cards are traceable verbatim to tool results; none was authored by
  the language model.
- **SC-007**: An automated check over the app's interface texts finds zero
  banned internal terms, and every interactive control is built from shared
  touch primitives that enforce 44 px — checked on the primitives and by a
  guard against controls built any other way.
- **SC-008**: Seeded violations are each caught by an automated check: a
  backend section depending on another; an app section importing another; a
  contract change the app does not handle; a Discogs address built in the
  app; a secret in the built app.
- **SC-009**: With one section reported as not enabled, its entry points are
  absent from the thread, the other sections work, and every request to that
  section is refused by the server — verified without changing any section's
  code.
- **SC-010**: On a phone, the owner goes from tapping the home-screen icon to
  the camera being one tap away in under 5 seconds on the home LAN, and scans
  thirty records in one session with the thread staying readable — one
  session card, not thirty messages.
- **SC-011**: The two-user isolation suite of feature 029, extended to drive
  the sectioned API, shows zero cross-user reads or writes.
- **SC-012**: On a machine where the new app was never built, every existing
  command and the existing page work, and the server reports the new app as
  unavailable in one clear line.

## Assumptions

- This feature is roadmap item D2. Identity, the database and the admin
  screen (D3), hosted deployment and TLS (D4), Discogs OAuth and first-use
  onboarding (D5), usage, caps and balance warnings (D6), persisted history
  (D7) and in-app collection browsing (D9) are out of scope. The spec number
  030 and the branch name are kept from the first draft.
- **The UX brief is the source for the experience.** Its principles, flows,
  vocabulary and closed decisions are adopted. Where this spec quotes a
  Spanish text, the brief's wording is the reference. Sample data in the
  screens (records, counts, amounts, user names) is illustrative.
- **Functional parity, with stated differences.** The new app does everything
  the existing page does, differently presented. The deliberate differences
  are the brief's: one tap to add, one tap for an extra copy when the
  duplicate was shown, sessions, structured answers, Spanish.
- **Composition with feature 029.** The sectioned API is part of what each
  user context serves; how it composes with 029's "one app instance per user
  context" is a planning decision. The outcome is fixed: existing contracts
  verbatim, pre-existing tests unmodified, isolation preserved.
- **Cover images in answers.** The local copy did not store cover images;
  planning (research R9) adds one optional thumbnail address per record,
  taken from the listing the sync already fetches. Rows show a cover after
  the next sync and a neutral placeholder until then, or when a record has
  none.
- **The local copy still goes out of date after an add.** Records added by
  scanning are completed in the local copy only by the next sync, as today;
  chat answers do not include them until then, and the header says so.
  Completing each added record at add time is a recorded candidate for a
  separate feature (it touches the add path, the local copy and the mid-sync
  protection, and the existing page too).
- **Edition detail is a documented future improvement.** Screen B5b and its
  source stay in `docs/ux/` as the design for it. When it is built it adds a
  capability to the Scan section (additive within its version) and one
  Discogs request per detail opened.
- **Suggestions are fixed in this feature**, as the brief allows. Suggestions
  computed from the conversation are a later improvement.
- **Retrying a failed move** is done by asking again; a per-record retry
  control has no design yet (brief, pending) and is not required here.
- **The sync queue** behind another user (brief, pending) belongs to D5.
- **Scan-session grouping is per device**, as the brief decides ("client
  state in D2"). A second device sees the shared conversation but not the
  first device's session card.
- **Chat stays non-streaming**; token streaming is a recorded backlog item.
- **The existing page stays the default address** until a later feature
  retires it; the new app is served alongside it at its own address, from the
  same origin as the API.
- **English is not provided.** The interface ships in Spanish only; texts are
  kept so that a second language can be added later.
- **A build toolchain for the app is a new prerequisite** on machines that
  build it. Machines that only run the existing commands are unaffected.
- **Recorded follow-ups stay out**: the `date_added` recency gap, web
  `--full` sync and the 429 backoff escalation. The "other pressings look
  repeated" finding of 028 is addressed by the brief's editions sheet
  (FR-020). The unknown-skip finding is fixed for the sectioned API only
  (FR-006).
- **Real-device review of the screens is part of validation.** The screens
  were drawn at 390 × 844 and not tried with the keyboard open or with long
  threads; FR-039 makes that a requirement rather than an assumption.
