# Feature Specification: First external tester round — trustworthy matches and chat answers

**Feature Branch**: `031-first-tester-round` (drafted on `claude/collection-agent-roadmap-boujgu`)
**Created**: 2026-12-25
**Status**: Draft
**Input**: User description: "Start spec 031 from the first external tester's feedback (four screen recordings, two screenshots, two voice notes, 2026-12-18; record in `tester-feedback.md`). Fix what is confirmed and does not depend on the tester's session journals: the chat answering '0 discos' while the header shows records; suggestions that contradict what the photo says; digital releases suggested for a physical record; the person not seeing what the app read; reading failures that are neither explained nor recorded; no guidance on what to photograph. Search-side changes are to be decided on real Discogs results, replayed from what the recordings show."

## Context

Until now the collection app had one user: its author, with a collection of
about four hundred records, who knows what the app does underneath. On
2026-12-18 a second person ran their own copy and used it for an afternoon.
The record of that session is in [`tester-feedback.md`](tester-feedback.md).

Two things went well: six records were identified from a single photo and
added, and moving records to a folder worked every time. Two things went
badly enough to make the app untrustworthy for a new person:

- **The chat said the collection was empty** while the header showed four,
  then seven records — before a sync and after it. Reproduced since: on a
  healthy collection, with the default model, "Dame lista" and "Mostrame
  todos mis discos" answer "no tenés discos" every time, and the app's own
  suggestion "¿Cuántos discos tengo?" half the time. The chat cannot ask for
  the whole collection, so it asks for a folder that does not exist.
- **The app proposed wrong records with full confidence.** A clearly printed
  title and catalog number produced a country CD; the label of the same
  record produced a digital file by another artist, with the line "Coincide
  el catálogo de tu foto". In both cases what the app had read from the photo
  contradicted what it suggested, and nothing checked.

The rest of the feedback is about the person not knowing what the app is
doing: what it read, why a reading failed, what it wants to be shown. The
tester wrote a record's details by hand, photographed the note, was told the
record was not found, and concluded the handwriting had not been read. It had.

The cases were replayed on 2026-12-25 against the live Discogs search and
the default reading model (results in `tester-feedback.md`). With a perfect
reading the search finds every one of the tester's records. What breaks it is
a reading that is slightly off — a catalog number with one wrong letter, a
name with one wrong letter — combined with a search that accepts the first
thing a catalog lookup returns and gives up when an exact lookup returns
nothing. In every failing run the title had been read correctly and was never
used.

This feature fixes those. It does not add ways in (barcode mode, QR codes);
those are a separate feature.

Terms used throughout:

- **What was read** — the values the app extracted from a photo: artist,
  title, label, catalog number, barcode, track names.
- **Suggestion** — the one release a match card presents as "Creo que es esta
  edición".
- **Agreement** — a suggestion agrees with what was read when the values read
  from the photo are consistent with that release; a suggestion **contradicts**
  it when a value that was read clearly points elsewhere.
- **Local copy** — the app's copy of the collection, refreshed by a sync.
- **Pending records** — records added by scanning since the last sync, which
  the local copy does not hold yet.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - The chat agrees with the header (Priority: P1)

A person asks the chat how many records they have, or to list them. The
answer is consistent with what the header shows at that moment. If they have
scanned records that are not synced yet, the chat says so instead of saying
the collection is empty. After a sync, the next answer reflects the synced
collection, whatever earlier answers in the same conversation said.

**Why this priority**: The chat stated a falsehood, repeatedly, to a new
person, in the first minutes. The header beside it showed the true number.
Nothing else in the app matters if its answers cannot be believed.

**Independent Test**: On a collection with records, ask "¿Cuántos discos
tengo?", "Dame lista" and "Mostrame todos mis discos" in fresh conversations:
each answer gives the true count or shows the records. With an empty local
copy and four pending records, ask the count: the answer mentions the four
pending records and does not say the collection is empty. Sync, ask again in
the same conversation: the answer gives the synced count.

**Acceptance Scenarios**:

1. **Given** a local copy with zero records and N records added by scanning
   since, **When** the person asks how many records they have, **Then** the
   answer says N records were added and are not synced yet, offers to sync,
   and never states that the collection is empty.
2. **Given** a local copy with zero records and nothing pending, **When** the
   person asks, **Then** the answer says the collection is empty, as today.
3. **Given** a conversation in which the chat answered "empty" before a sync,
   **When** a sync completes and the person asks again, **Then** the answer
   reflects the synced collection.
4. **Given** any state, **When** the chat states a count of records, **Then**
   it equals the count the header shows, or the answer says why they differ
   (records not synced yet).
5. **Given** a non-empty local copy with pending records, **When** the person
   asks for the count, **Then** the answer gives the synced count and mentions
   the pending ones once.
6. **Given** a local copy with records, **When** the person asks for all of
   them without naming any condition ("dame lista", "mostrame todos mis
   discos"), **Then** the answer shows the records (up to the usual limit,
   saying how many there are in total) and never says there are none.
7. **Given** a local copy with records, **When** the person asks about "all
   folders", "the whole collection" or similar, **Then** that is understood
   as every record, not as a folder by that name.

---

### User Story 2 - A suggestion never contradicts the photo (Priority: P1)

A person photographs a record. If the app proposes a release as "Creo que es
esta edición", that release agrees with what the app read. When a search
returns releases that contradict what was read — another title, another
label — the app does not present any of them as its suggestion: it keeps
looking with the other things it read, and if nothing agrees, it says it did
not find the record and shows the way forward.

**Why this priority**: One tap adds the suggestion to the person's real
Discogs collection. A confident wrong suggestion is the most expensive error
the app can make, and it made it three times in one afternoon on photos a
person can read at a glance.

**Independent Test**: With recorded search results for the tester's cases S1
and S2 (a catalog search that returns only releases with a different title
and label), the scan ends with no suggestion carrying "Creo que es esta
edición", and the person is offered what was read and the ways to continue.

**Acceptance Scenarios**:

1. **Given** a photo where title and catalog number were read, and a catalog
   search whose results all carry a different title and label, **When** the
   scan completes, **Then** none of those results is presented as the
   suggestion.
2. **Given** the same photo, **When** the catalog search is discarded,
   **Then** the app searches with the title and artist it read before giving
   up.
3. **Given** a search result that agrees with what was read on title or
   artist, **When** the scan completes, **Then** it can be the suggestion, as
   today.
4. **Given** a photo where only the label's name was read, **When** the scan
   finds releases of that label, **Then** they are offered as possibilities
   to choose from, not as "Creo que es esta edición", and no result is
   pre-selected for a one-tap add.
5. **Given** a suggestion, **When** the card states a reason ("Coincide el
   catálogo de tu foto"), **Then** that reason is true of the suggestion and
   of what was read, as today — and a catalog match alone is not shown as the
   reason when the title read from the photo contradicts the release.
6. **Given** results that were not discarded but do not clearly agree either,
   **When** the card is shown, **Then** it says so in plain words and asks the
   person to check before adding.

---

### User Story 3 - A physical record gets a physical release (Priority: P2)

A person holding a record photographs it. The suggestion is a release they
could be holding: vinyl, CD, cassette. A digital-only release (files) of the
same title is not the suggestion when a physical one was found, and is listed
after the physical ones among the other editions.

**Why this priority**: It is wrong every time and the person has to open the
editions list to fix it. Lower than US1–US2 because the right record was
found; only the edition was off.

**Independent Test**: With recorded results where the first result is a
digital release and a later one is a 12" of the same master, the suggestion is
the 12".

**Acceptance Scenarios**:

1. **Given** search results that include both physical and digital-only
   releases agreeing equally with what was read, **When** the scan completes,
   **Then** a physical release is the suggestion.
2. **Given** results that are all digital-only, **When** the scan completes,
   **Then** the card says only digital editions were found and does not offer
   a one-tap add as if it were the record in hand.
3. **Given** the other-editions list, **When** it is shown, **Then** physical
   editions come before digital-only ones.
4. **Given** an exact catalog match on a physical release, **When** ranking
   is applied, **Then** it still comes first (024's exact-catalog ordering is
   preserved among physical releases).

---

### User Story 4 - The person sees what the app read (Priority: P2)

Whenever a photo was read, the card shows what the app took from it, in the
person's words: artist, title, label, catalog number. When nothing was found,
the person can correct that text and search again without retyping it.

**Why this priority**: It turns "it didn't work" into "it read the title
wrong" or "it read it right and Discogs doesn't have it". The tester's
handwritten note was read correctly and they concluded the opposite. It also
gives the correction a starting point.

**Independent Test**: Photograph a note with artist and title that Discogs
does not have under that spelling: the card shows the artist and title that
were read; "Escribir artista y título" opens with them already in the field.

**Acceptance Scenarios**:

1. **Given** a photo that was read and no record found, **When** the "¿Cómo
   lo buscamos?" card is shown, **Then** it shows the values read, each named
   in plain words, and no internal term.
2. **Given** that card, **When** the person chooses to type the name,
   **Then** the field already holds the artist and title that were read, and
   they can edit it before searching.
3. **Given** a photo from which nothing was read, **When** the card is shown,
   **Then** it says nothing could be read, as today, and shows no empty list.
4. **Given** a match card with a suggestion, **When** it is shown, **Then**
   the person can see what was read from their photo without leaving the
   card.
5. **Given** a value that was read but looks unreliable to show (very long,
   or a block of small print), **When** the card is built, **Then** it is
   shortened or left out rather than filling the card.

---

### User Story 4b - One wrong letter does not end the search (Priority: P2)

A person photographs a record, or a note with its details, and one of the
values is read slightly wrong. Instead of "no lo encontré", the app looks
again with less: the title alone, the title with the label, the artist alone.
What it finds that way is shown as a short list of possibilities to choose
from — not as its suggestion — together with what it read.

**Why this priority**: Replayed, the tester's handwritten note and shop
sticker each failed on a single letter while the artist or the title had been
read correctly; searching by that one value returns the record. It ranks
below US2 because nothing wrong is added to the collection: the person is
only left without an answer.

**Independent Test**: With a reading whose artist is one letter off and whose
title and label are right (the tester's sticker), the scan ends with a list
that contains the right record, presented as possibilities.

**Acceptance Scenarios**:

1. **Given** a reading with artist and title where the exact search finds
   nothing, **When** the scan continues, **Then** the app searches with the
   title alone, with the title and the label, and with the artist alone, and
   shows what those find.
2. **Given** results found that way, **When** the card is shown, **Then**
   they are a list to choose from under a plain heading saying the exact
   record was not found, no result is pre-selected for a one-tap add, and the
   values read are shown (US4).
3. **Given** results found that way that agree with every value read except
   one, **When** the list is ordered, **Then** those come first.
4. **Given** the looser searches also find nothing, **When** the card is
   shown, **Then** it is the "¿Cómo lo buscamos?" card with what was read.
5. **Given** a name typed by the person that finds nothing, **When** the
   search continues, **Then** the same looser searches are tried on its
   words, and the outcome is shown the same way.
6. **Given** any scan, **When** looser searches are used, **Then** their
   number is bounded and the person is not kept waiting noticeably longer
   than a scan that fails today.

---

### User Story 5 - A failed reading says why, once, and is recorded (Priority: P2)

When the app cannot read a photo, the person sees one card that tells them
whether to simply try again (the reading service did not answer) or to take
a different photo (it answered, but could make nothing of the image). The
failure and its cause are written to the session's record, so a failure can
be understood afterwards without asking the person to reproduce it.

**Why this priority**: It happened three times in eleven minutes and nobody
can say why: the cause is returned by the server, dropped by the app, and
written nowhere. Without it the next round of feedback will be as blind as
this one.

**Independent Test**: Make the reading service fail: the thread shows one
card with "Reintentar"; the session record gains a line for that attempt with
the kind of failure.

**Acceptance Scenarios**:

1. **Given** a reading that failed because the service did not answer or
   refused, **When** the card is shown, **Then** it says the photo could not
   be read right now and offers to retry the same photo.
2. **Given** a reading that failed because the answer could not be used,
   **When** the card is shown, **Then** it suggests a different photo.
3. **Given** any failed reading, **When** the thread is shown, **Then**
   exactly one card refers to that attempt.
4. **Given** any failed reading, **When** the session record is read
   afterwards, **Then** it holds one entry for the attempt with the kind of
   failure and enough detail to tell a busy service from an unreadable
   image, and no secret.
5. **Given** a failed reading that a newer scan superseded, **When** the
   record is read, **Then** nothing was written for it (as for any superseded
   scan).

---

### User Story 6 - The app says what to photograph (Priority: P3)

Before the first photo, and again when a photo could not be matched, the app
tells the person what works: the catalog number on the label or the spine,
the barcode, the back cover — and that it reads text, it does not recognise
pictures.

**Why this priority**: The tester assumed the app compares the photo with
Discogs' images and photographed front covers and artwork. One sentence
changes what people point the camera at. Lowest priority because it changes
no behavior.

**Independent Test**: Open the app with an empty thread: the greeting says
what to photograph. Fail a scan: the card's hint names the label and the
catalog number.

**Acceptance Scenarios**:

1. **Given** an empty thread, **When** the person sees the greeting, **Then**
   it says in one or two short sentences what to photograph and that the app
   reads the text on the record.
2. **Given** a photo with nothing readable, **When** the card is shown,
   **Then** its hint names the label, the catalog number and the barcode.
3. **Given** a person who has already added records in this session,
   **When** they scan again, **Then** the guidance is not repeated on every
   card.

---

### User Story 7 - Editions are editions, and a session reads cleanly (Priority: P3)

The "Otras ediciones" list holds other pressings of the same record. Other
search results that are different records are not mixed into it as if they
were editions. In a session, the notice "No pude comprobar si ya la tenés" is
not repeated on every card when the only thing that changed since the last
sync is what this session added; and a record that was already moved no
longer offers to be moved.

**Why this priority**: Polish that the tester ran into constantly but worked
around.

**Independent Test**: Scan a record with real other pressings and unrelated
search results: the list separates them. Add two records after a completed
sync: the second card checks ownership normally. Move a record: its card no
longer offers the move.

**Acceptance Scenarios**:

1. **Given** search results that include other pressings of the suggestion's
   master and releases of other masters, **When** the list is opened,
   **Then** the other pressings are shown as editions and the rest, if shown
   at all, under a separate plain heading. (The tester's case is S4: eight
   different records of one label listed as "Otras ediciones". Releases of
   the same master on other labels are editions and stay in the list.)
2. **Given** a list row, **When** it is marked as matching the photo,
   **Then** the mark means the same as on the match card (US2), not merely
   that it came from the same search.
3. **Given** a complete local copy and records added only in this session,
   **When** another record is scanned, **Then** the card says whether the
   person already has it — counting this session's additions — instead of
   saying it could not check.
4. **Given** a local copy that is out of date for any other reason, **When**
   a record is scanned, **Then** the card says it could not check, as today.
5. **Given** a record of a session card that was moved to a folder, **When**
   the card is shown, **Then** it no longer offers to move that record.

---

### Edge Cases

- **Nothing agrees and nothing contradicts**: only a barcode was read and one
  release matches it. A barcode match is agreement by itself; nothing else is
  needed.
- **Compilations and split records**: the artist read from the photo may be
  one of many, or "Various". A different artist alone is not a contradiction
  when the title agrees.
- **Titles that differ by edition** (a "Remixes" suffix, a "12\"" in the
  title, an "EP" added or dropped): small differences are not contradictions.
  The rule must reject "Lip Service" for "Detroit On The Move Vol. 2" and
  accept "Breakout" for "Breakout 12\"".
- **Catalog number misread by one character** ("UAR" read as "VAR"): the
  catalog search then returns an exact match on the wrong catalog. Agreement
  on the title is what catches it (US2); the exact catalog match must not
  override a contradicting title.
- **A record Discogs does not have**: every search returns nothing or only
  contradicting results. The honest outcome is "no lo encontré", with what was
  read.
- **Only digital editions exist** for a title: say so (US3 scenario 2); do
  not hide the result.
- **Zero records and not synced yet at all** (no local copy): unchanged — the
  chat says it has to bring the collection first.
- **Pending count unknown** (the server restarted since the adds): the chat
  says there are changes not synced yet without a number, as the header does.
- **A long conversation across several syncs**: each answer reflects the
  collection at the time of the question.
- **The existing tabbed page and the eval**: they share the search with the
  new app. Their suggestions change the same way; that is intended. The eval
  must still be comparable run to run (see Assumptions).
- **What was read contains text the person never saw as such** (small print,
  a distributor's address): it is not shown (US4 scenario 5).

## Requirements *(mandatory)*

### Functional Requirements

**Chat answers (US1)**

- **FR-001**: When the local copy holds zero records and records were added
  by scanning since the last sync, every chat answer about the collection
  MUST say that those records exist and are not synced yet, and MUST NOT
  state that the collection is empty.
- **FR-002**: When the number of pending records is known, the chat MUST be
  able to state it; when it is not known, it MUST say there are changes not
  synced yet.
- **FR-003**: An answer about the collection MUST be based on the local copy
  as it is when the question is asked. A result obtained earlier in the
  conversation MUST NOT be reused for a later question once the local copy
  has changed.
- **FR-004**: The rule that stops the chat from repeating an identical lookup
  MUST apply within one answer only. (A precaution: the reproduction did not
  show this rule causing a wrong answer.)
- **FR-004a**: A request for the collection with no condition MUST return
  every record (subject to the usual list limit, with the true total), and a
  count of the whole collection MUST be obtainable from any lookup the chat
  can use for listing. Asking with no condition MUST never yield "no
  records" on a collection that has records.
- **FR-004b**: Words that mean "everything" where a folder is expected —
  "all", "todas", the name of Discogs' catch-all folder — MUST be understood
  as every record. A folder name that does not exist MUST be reported as an
  unknown folder, with the folders that do exist, never as an empty
  collection.
- **FR-005**: A record count stated by the chat MUST match the header's count
  for the same moment, or the answer MUST name the difference.
- **FR-006**: The fix for FR-001 to FR-005 MUST NOT rely on the model's
  instructions alone: the facts the answer needs (record count, whether the
  copy is current, pending records) MUST be supplied to each answer by the
  server from the same source the header uses.

**Agreement between suggestion and photo (US2)**

- **FR-007**: A release MUST NOT be presented as the suggestion when a title
  or label read from the photo contradicts it.
- **FR-008**: The comparison MUST tolerate the ordinary differences between
  what is printed and how Discogs writes it: letter case, accents,
  punctuation, format words ("EP", "12\"", "LP"), edition suffixes, word
  order of "Artist – Title", and "Various" as an artist.
- **FR-009**: When every result of a search is discarded by FR-007, the app
  MUST continue with the remaining ways of searching it has, using the other
  values read, before reporting that nothing was found.
- **FR-010**: A match based only on the label's name MUST NOT be presented as
  the suggestion. Its results MAY be offered as a list to choose from, with
  no result pre-selected for a one-tap add.
- **FR-011**: The reason line of a match card MUST NOT state a catalog match
  when the title read from the photo contradicts the release.
- **FR-012**: A barcode match is agreement by itself and MUST NOT be
  discarded by FR-007.
- **FR-013**: When a result is kept but agreement could not be established
  (nothing comparable was read), the card MUST say the person should check it
  before adding.
- **FR-014**: The outcome of the check — which results were discarded and
  why — MUST be written to the session record with the scan, so a wrong or
  missing suggestion can be explained afterwards.

**Physical first (US3)**

- **FR-015**: Among results that agree equally with what was read, a
  physical release MUST be preferred over a digital-only one as the
  suggestion and in the order of the other editions.
- **FR-016**: When only digital-only releases were found, the card MUST say
  so and MUST NOT present one as the record in hand.
- **FR-017**: The exact-catalog ordering introduced by 024 MUST be preserved
  among physical releases.

**What was read (US4)**

- **FR-018**: A card produced by a photo MUST show the values read from it —
  artist, title, label, catalog number, barcode — each under a plain Spanish
  name, when any was read.
- **FR-019**: Choosing to search by name after a photo MUST start from the
  artist and title that were read, editable.
- **FR-020**: Values unsuitable for display (long blocks, small print) MUST
  be shortened or omitted.
- **FR-021**: No internal term or field name is shown (030's rule).

**Looser searches (US4b)**

- **FR-021a**: When every exact way of searching finds nothing, or everything
  it found was discarded by FR-007, and a title or an artist was read, the
  app MUST search again with fewer values — at least the title alone, the
  title with the label, and the artist alone — before reporting that nothing
  was found.
- **FR-021b**: Results of a looser search MUST be presented as possibilities
  to choose from, never as the suggestion, with no result pre-selected for a
  one-tap add.
- **FR-021c**: Among those results, the ones that agree with more of what was
  read MUST come first.
- **FR-021d**: The same looser searches MUST apply to a name the person
  typed.
- **FR-021e**: The number of additional searches per scan MUST be bounded and
  settings-sourced, and each one counts against the shared Discogs budget
  like any other request.
- **FR-021f**: A label value MUST NOT narrow a catalog search when it is not
  confirmed as a label by the results; a catalog search that finds nothing
  with the label MUST be tried without it.

**Reading failures (US5)**

- **FR-022**: A failed reading MUST produce exactly one card in the thread.
- **FR-023**: The card MUST distinguish, in plain words, "try the same photo
  again" from "take a different photo".
- **FR-024**: Every failed reading that was not superseded MUST be written to
  the session record with the kind of failure and a short detail. The detail
  MUST NOT contain a credential or the photo.
- **FR-025**: The kinds of failure MUST at least tell apart: the reading
  service refused or was busy; it did not answer in time; it answered with
  something unusable.

**Guidance (US6)**

- **FR-026**: The empty thread MUST say what to photograph and that the app
  reads text on the record.
- **FR-027**: The hint on a card for an unreadable photo MUST name the label,
  the catalog number and the barcode.
- **FR-028**: Guidance MUST NOT be repeated on every card of a session.

**Editions and session (US7)**

- **FR-029**: The other-editions list MUST separate other pressings of the
  suggestion's master from other search results.
- **FR-030**: "Coincide con tu foto" on a list row MUST follow the same rule
  as the match card.
- **FR-031**: When the local copy was complete at the last sync and the only
  changes since are records added in this session, the ownership check MUST
  answer normally, counting those additions.
- **FR-032**: A session card MUST NOT offer to move a record that was already
  moved from it.

**Across the feature**

- **FR-033**: Every write to Discogs keeps its existing gate: nothing is
  added or moved without a tap on a button that names the action.
- **FR-034**: The versioned API's existing response fields keep their
  meaning; additions are additive. The published API description is
  regenerated in the same change.
- **FR-035**: All new text the person reads is in the app's one text catalog,
  in Spanish, with no internal term (030's guards apply).
- **FR-036**: The changes to how search results are checked and ordered apply
  to every surface that uses the search (the new app, the tabbed page, the
  eval), from one shared place.
- **FR-037**: The tester's cases in `tester-feedback.md` that this feature
  addresses (C1, C2, S1–S4, S8–S10, R1, R2, I1, I3) MUST each be covered by
  an automated test built from a recorded input: the readings and the Discogs
  results captured in the 2026-12-25 replay, as text. The tester's images are
  not added to the repository.

### Key Entities

- **What was read**: the values taken from one photo; already produced by the
  scan, now also shown to the person and used to check results.
- **Agreement outcome**: for each search result — agrees, contradicts, or
  cannot tell — with the value that decided it.
- **Collection facts**: record count, whether the local copy is current, and
  pending records, as one set of facts used by the header and by every chat
  answer.
- **Reading failure**: one failed attempt to read a photo, with its kind and
  a short detail, in the session record.
- **Session record**: the existing per-session journal of scan outcomes; gains
  reading failures and agreement outcomes.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: In the tester's situation (empty local copy, N records added by
  scanning), 100% of collection questions get an answer that mentions the N
  pending records and none says the collection is empty.
- **SC-002**: After a sync, the first question in the same conversation gets
  the synced count, in 10 out of 10 runs against the live model.
- **SC-002a**: On a collection with records, "¿Cuántos discos tengo?", "Dame
  lista" and "Mostrame todos mis discos" are each answered correctly in 10
  out of 10 fresh conversations against the default model (measured before
  this feature: 2 of 4, 0 of 4 and 0 of 4).
- **SC-003**: For the tester's cases S1 and S2, replayed from recorded search
  results, the app presents no suggestion that contradicts the title read:
  0 confident wrong suggestions out of the replayed cases.
- **SC-004**: For case S3, the suggestion is the vinyl release.
- **SC-004a**: On the five frames of the 2026-12-25 replay, three runs each
  with the default reading model: no run presents a wrong record as the
  suggestion (measured before: 6 of 15), and the right record is the
  suggestion or in the offered list in at least 12 of 15 runs (measured
  before: 3 of 15).
- **SC-005**: Replaying the owner's most recent identification eval through
  the changed search loses no previously correct identification because of
  this feature (0 hit-to-miss changes attributable to it), and the count of
  wrong first suggestions does not increase.
- **SC-006**: Every failed reading in a session appears in the session record
  with its kind: 100% of non-superseded failures.
- **SC-007**: A person shown a "no lo encontré" card can say what the app
  read from their photo without leaving the card.
- **SC-008**: A new person, without instructions, photographs a label or a
  catalog number rather than artwork for their second record, after reading
  the greeting (owner's observation with one new tester).
- **SC-009**: All pre-existing automated tests pass; any test changed because
  it pinned the old behavior is listed with the reason.

## Assumptions

- **Scope is what the first tester round confirmed.** Not included, each a
  candidate for its own feature: a barcode-only way in and QR decoding;
  choosing the destination folder before a session (roadmap D5 makes the scan
  folder editable); preferring regular pressings over test pressings, white
  labels or unofficial releases (S6 — one case, and a person may well own the
  test pressing); correcting spelling by similarity (fuzzy matching) — the
  looser searches of US4b use fewer values, they do not guess at spellings;
  the reading model and its instructions.
- **The search-side requirements rest on the 2026-12-25 replay**, not on the
  tester's session records, which were not available. The replay used frames
  cut from the recordings, which are lower resolution than the original
  photos; the readings it produced reproduced two of the tester's wrong
  suggestions exactly, which is the basis for treating it as representative.
- **Looser searches were out of scope in the first draft** and came in after
  the replay showed two cases (S8, S10) failing on one letter with a correct
  artist or title available.
- **The reading failures (R1) are not diagnosed by this feature**, only made
  diagnosable. Their cause is unknown.
- **Changing suggestions changes the eval's numbers.** That is intended and
  measured with the replay mode (025), which re-runs the search over recorded
  readings and isolates the search's effect from the reading model's
  variance.
- **The tabbed page** is not edited; it shows whatever the shared search
  returns. Its own wording for a missing suggestion is whatever it shows today
  for "no candidates".
- **The chat failure was measured with the default model.** The owner runs
  a different model and did not meet it in 030's validation; a new person
  gets the default. The success criteria are measured on the default.
- **Local mode, one user**, as in 030. Nothing here depends on sign-in,
  hosting or per-user Discogs connections.
- **The 429 back-off that never escalates** (recorded in 029, seen again in
  030's replay 9) is not part of this feature.
- **No new dependency** is expected.
