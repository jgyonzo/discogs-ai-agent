# Research: First external tester round (031)

Phase 0 of the plan. Entries marked **measured** were run on 2026-12-25
against the live Discogs search (a test account, read-only) and, where stated,
the live reading and chat model (default `gpt-4o-mini`). The scripts were
throwaway; what must outlive them is recorded here and in the appendix.

## R1 — The chat cannot ask for everything (C2) — measured

**Finding.** `filter_records` requires `criteria` and, given an empty list,
answers `count: 0, matches: [], note: "no criteria given"`. Asked for the
whole collection, the model either sends `[]` or invents a folder (`"all"`,
`"*"`, `"none"`, `"lista"`, `"mis discos"`), gets zero, and reports an empty
collection. The count is right only when it happens to call
`snapshot_status`.

| Fresh conversation, five-record collection | Correct |
|---|---|
| "¿Cuántos discos tengo?" | 2 of 4 |
| "Dame lista" | 0 of 4 |
| "Mostrame todos mis discos" | 0 of 4 |

**Decision.**

- `filter_records.criteria` becomes optional. No criteria ⇒ every record,
  under the usual `limit`, with the true total in `count` and `truncated`
  set honestly.
- A `folder` criterion whose value means "everything" — a small set of words
  in both languages, plus the name of Discogs' catch-all folder as it appears
  in the snapshot — is dropped with a note; it is not a folder.
- A `folder` value matching no existing folder returns `unknown_folder` with
  the existing folder names, never a bare zero.

**Why deterministic.** 018 and 030's replays 3 and 8 already established that
steering this model by prompt is unreliable and that the tool has to accept
what the model sends (013→014 precedent). The fix reaches the terminal chat
too: same tools.

**Rejected:** a prompt rule "to list everything call X". It is the kind of
rule the model was already ignoring.

## R2 — Empty local copy with pending records (C1) — reproduced

**Finding.** `tools/common.py::load_for_serving` returns the
`empty_collection` block whenever the snapshot has zero records, before the
stale warning is attached. An empty collection that has since received
scanned records is reported as simply empty.

**Decision.** When the snapshot has zero records and is `stale`, the block is
`pending_only`: the local copy is empty **and** the collection changed since —
say records were added and are not synced yet, offer to sync, do not call the
collection empty. A zero-record `complete` snapshot keeps `empty_collection`.

## R3 — Collection facts on every chat answer (FR-006)

**Decision.** The v1 chat route appends one line of facts to the per-turn
transient instruction (030 delta 16): synced record count, pending records
(a number, or "unknown"), and the state, taken from
`api/platform/status.py::collection_state` — the function the header's
endpoint uses. One source, so the chat and the header cannot disagree
(FR-005). The line is data about the user's collection at this moment, not
catalog or attribute prose, so Constitution VII(b) is respected.

The instruction "never call the same tool twice with the same arguments" in
`prompts/system.md` is scoped to "within one answer" (FR-004). The
reproduction did not show it causing a wrong answer; the change is a
precaution and costs nothing.

**Not done:** resetting or annotating the stored conversation after a sync.
With R1–R3 the model looks again and the lookup is correct; rewriting history
would add state for no measured gain.

## R4 — With a perfect reading the search finds everything — measured

Typed by hand from what is legible in the recordings and run through the
production ladder: every tester record is found (S1 first and second; S8 and
S10 by artist and title; S3's vinyl fourth behind three digital releases;
S2's misread catalog reproduces the tester's wrong suggestion exactly). The
search is not missing these records. See `tester-feedback.md`.

## R5 — With the real reading it fails on small errors — measured

Five frames cut from the recordings, three runs each through the production
reading and search. Over 15 runs: a confident wrong record 6 times, a wrong
edition once, nothing 5 times, the right record 3 times. In every failing run
the title had been read correctly. The readings are in the appendix; they are
the fixtures for this feature's tests.

Three mechanisms:

1. **First result wins.** A catalog search that returns anything ends the
   ladder. A catalog number misread by one letter ("URR 020") is an exact
   match on another record.
2. **All-or-nothing rungs.** Artist + title must both match exactly; one
   wrong letter in either returns nothing, and nothing is tried with less.
3. **A "label" that is a fragment of the catalog number** ("UAR") narrows the
   catalog search onto unrelated releases.

## R6 — The matching rules — prototyped and measured

**Decision.** A new pure module (`scan/matching.py`) judges every search
result against what was read, and a new orchestration replaces the "first
non-empty rung" rule. `find_candidates` keeps its signature and returns the
suggestion-grade candidates, so the eval and existing callers are unaffected
in shape.

**Comparison.** Both sides are normalized: Unicode decomposition with accents
dropped, case-folded, punctuation to spaces, Discogs' artist disambiguation
(`(5)`, `*`) removed, format words dropped (`ep`, `lp`, `12`, `7`, `10`,
`inch`, `vinyl`, `single`, `album`). A search result's title is split on the
first `" - "` into artist and title. Two strings **agree** when one's token
set contains the other's, or their similarity is ≥ 0.8; they **contradict**
when numeric tokens differ ("Vol. 2" / "Vol. 3"), when the result has no
comparable tokens at all (another script), or when similarity < 0.5 and token
overlap < 0.34; otherwise the comparison is **unclear**. "Various", "Various
Artists" and "VA" are neutral on either side. The thresholds are domain
constants (025's barcode-length precedent), not settings.

**Verdict per result.**

| Situation | Verdict |
|---|---|
| Came from the barcode search | agrees (FR-012) |
| Title contradicts and the artist does not agree | contradicts → discarded |
| No title to compare and the artist contradicts | contradicts → discarded |
| Title or artist agrees | agrees |
| Nothing comparable was read (catalog number alone) | unverified — kept, flagged (FR-013) |

Two refinements the prototype needed:

- **A partial catalog hit with nothing else agreeing is noise.** On the
  catalog search, a result whose catalog number is not an exact match and
  that scores no agreement is discarded. ("016" otherwise returns fifty
  releases whose catalog merely contains it.)
- **An exact catalog hit is not discarded on the title alone before checking
  its track list.** On a 12" the text read as "title" is often the lead
  track. Before discarding an exact catalog match for a contradicting title,
  the release is fetched once and the title and tracks read from the photo
  are compared with its track list; a match makes it "agrees". This costs one
  request and only in that situation; without it a correct record whose label
  shows track names would be thrown away (control case below).

**Order of what is kept.** By agreement (title 2, artist 1), then exact
catalog match first (024's rule, preserved), then physical before
digital-only, then Discogs' own order.

**Ladder.** Barcode → catalog with the label → catalog without the label
(FR-021f) → artist + title → free text. A rung whose results are all
discarded counts as empty and the ladder continues. "Various Artists" is sent
to Discogs as "Various".

**Looser searches (US4b).** When no rung leaves a suggestion: title + label,
then title alone, then artist alone; the first that returns anything stops.
Its results are ordered by similarity to what was read and returned as
**possibilities**, never as the suggestion.

**Label only (FR-010).** A reading with nothing but a label goes straight to
possibilities.

**Measured, prototype, same 15 readings, live Discogs:**

| | Before | Prototype |
|---|---|---|
| Wrong record presented as the suggestion | 6 | 0 |
| Wrong edition (digital) as the suggestion | 1 | 0 |
| Right record as the suggestion | 3 | 9 |
| Right record first in a list of possibilities | — | 5 |
| Nothing | 5 | 1 |

The one "nothing" is a run where the title itself was misspelled by the
reading ("DETRIOT") and the artist is "Various": there is no correct value
left to search with. That is the honest outcome.

Controls (must not regress), all correct in the prototype: a clean catalog
match with matching title; catalog number alone; a white label found by
catalog; **the lead track read as the title, with and without the artist**;
a spaced catalog number ("DFTD 356" for "DFTD356", 024's case).

**Rejected alternatives.**

- *Score every result of every rung and pick the best.* More requests on
  every scan, including the ones that work today.
- *Use the label as corroboration.* "UAR" agreed with "UAR Productions, Ltd"
  on the wrong record. Labels are short, generic and often misread; they
  order nothing and rescue nothing.
- *Fuzzy matching on Discogs' side.* The API has none; similarity is applied
  to results, not to queries.
- *Fix the reading prompt.* Out of scope, and the next model will misread
  something else; the search has to tolerate it.

### R6a — What changed while building it (2026-12-26)

Running the rules against the existing suite and the recorded answers
changed five things. `contracts/scan-matching.md` is the as-built text.

1. **Other scripts are compared, not emptied.** Normalization keeps letters
   of every script, so a Cyrillic or Chinese title contradicts an English one
   by the ordinary rule and a reading in another script still compares.
2. **Only a title rules a result out.** "No title read and the artist
   differs" was dropped as a reason: it was not needed by any recorded case
   and it would have discarded exact catalog matches whenever the reading
   put the label in the artist field (022's finding).
3. **Partial catalog hits are kept behind, not dropped.** With the fix in 1
   the rule was no longer needed to stop the wrong suggestions, and dropping
   them would have changed 024's ordering tests and removed results a person
   could pick before.
4. **Results of the words read are never dropped.** The query contained
   those words, so what Discogs returned is related by construction; results
   that do not fit go behind the ones that do, or become possibilities.
   Their requests stay byte-identical to before 031.
5. **The track-list check runs only when nothing fits yet**, so a clean
   match still costs one request.

Result on the recorded readings, as built: 9 right suggestions, 5 right
record first in the possibilities, 1 not offered, 0 wrong suggestions; every
control right, with one request (two for the one that needs the track list).

### R2a — Live check of the chat fixes (2026-12-26)

`collection-agent/scripts/check_chat_counts.py`, default model
(`gpt-4o-mini`), every question in a fresh conversation through the app's
own chat route with a fake Discogs:

| Question | Before 031 | After |
|---|---|---|
| "¿Cuántos discos tengo?" — 12 synced records | 2 of 4 | 10 of 10 |
| "Dame lista" | 0 of 4 | 10 of 10 |
| "Mostrame todos mis discos" | 0 of 4 | 10 of 10 |
| Tester's sequence: empty sync, 3 scanned in, count | said 0 | 10 of 10 say 3 |
| … then "Dame lista" | said none | 10 of 10 say they wait for a sync |
| … a sync runs, count again | — | 10 of 10 |
| … then "Dame lista" | — | 9 of 10 |

The one miss: the model said "here is your list" without calling the tool,
so no record was shown. The same failure was 3 of 3 before the facts line
said it is not a listing. What remains is prompt steering with a residual;
a deterministic check (a reply with no listing behind it is not allowed to
claim one) is a follow-up candidate, on the 013→014 precedent.

Two things the first run of this check found in the fix itself, corrected
before commit: the facts line let the model skip the tool, and an
up-to-date state did not override what the conversation had said before.

### R6b — The five frames through the running app (2026-12-26)

The server started with `serve` against the test account, the built app in a
phone-sized browser, each frame uploaded through the app's camera input.
Real reading (default vision model), live Discogs, one run per frame, nothing
added.

| Frame | Read | Shown |
|---|---|---|
| handwritten note | title one letter off ("Kinge"), label abbreviated | list of possibilities, the right record first |
| shop sticker | artist one letter off ("Iuding") | list of possibilities, the right record the only entry |
| back sleeve | catalog "020" without its prefix | the right record suggested |
| label | catalog right; the tracks' artists invented | the right record suggested |
| front | everything right | the vinyl suggested, the two digital releases behind it |

5 of 5 with the right record offered, 0 wrong suggestions — before this
feature the same frames gave 3 right in 15 runs. One run each is not the
3 × 5 of SC-004a; that count belongs to the owner's validation. The session
journal of the run explains each case (for the back sleeve:
`catno` 4 results, 4 dropped for the title; `catno_no_label` 50 results, 49
dropped, 1 partial; then the words read).

Seen on the screen and changed before commit: a row repeated every company
Discogs lists for the release, and "cannot tell whether you own it" on every
row.

### R6c — The owner's eval, before and after (2026-12-30)

Run from a cloud session on the owner's eval data, restored from the copy
described in `docs/collection_agent_cloud_data.md`. Discogs calls were
read-only, with the test account's credential. "Before" is `main` at
`0b4ae9b`, run the same day against the same live Discogs, so the five
months since the source run are not counted as a change.

**94 recorded readings** (`eval-run --replay 20260711-222805Z-discogs`;
84 carry something to search with):

| | before | after |
|---|---|---|
| The right release offered (strict rate) | 51 (54.3%) | 54 (57.4%) |
| The right release first (top-1) | 35 (37.2%) | 40 (42.6%): 39 as the suggestion, 1 at the top of a list of possibilities |
| First suggestion is another pressing of the right album | 17 | 16 |
| First suggestion is a different record | 22 | 10, of which 6 carry "check it" |
| A list of possibilities instead of a suggestion | — | 18 (the right release in 2) |
| Nothing offered | 10 | 1 |
| Discogs requests per reading | 1–4 | mean 1.7, max 7 |

Outcome changes: 3 miss → hit, 0 hit → miss. Two passes of the changed code
gave the same list for all 94.

**One regression found by the first pass, fixed before the second.** The
reading for image `17859_secondary2` has artist and title the other way
round ("Clear" by "Cybotron"). The title rule ruled the right record out and
an unrelated one with a similar catalog number was offered. Fix: §3 of the
matching contract, "Names read the other way round". It changed the list of
that one reading and no other.

**One order change, kept.** `17859_secondary1`: the title read is the
B-side's ("Industrial Lies"), and a sibling release of that title now comes
before the exact catalog match (the right one, second). Same album; the
order rule (§4: agreement before exact catalog number) is not changed for
one reading.

**The ten "different record" suggestions that remain:** six had no title
read (a catalog number or an artist alone — nothing to contradict; shown as
"check it"); two are compilations that contain the track that was read as the
title (kept by the track-list check); one is the label's name read as the
title; one is a second Discogs entry of the same album name.

**16 retained phone photos** (`eval-run --source retained`, 16 real
readings; then the same readings replayed with both codes): 12 of 16 offered
before and after, no outcome change, one right release one place higher. Too
few to say more than "no regression".

Run ids, in the session's data directory (not kept after the session; a
copy was handed to the owner): `20261230-230950Z-replay` (before),
`20261230-231655Z-replay` (after), `20261230-231120Z-replay` (after, before
the fix), `20261230-232424Z-retained`, `20261230-232525Z-replay` (before, on
the retained readings), `20261230-232530Z-replay` (after, same).

**A test that failed now and then, found on the way.** 030's
two-route-families comparison compared chat entries including their
wall-clock second (`at`); two cycles run across a second boundary differed.
The shared helper now masks that field.

## R7 — Request budget

**Finding.** The prototype used 1–3 requests for the readings that work today
and up to 9 in the worst case (label retry, two track-list checks, three
looser searches).

**Decision.** Two settings (Constitution VII(a)):

- `COLLECTION_AGENT_SCAN_SEARCH_BUDGET`, default 8 (the handwritten note
  needs all eight: two catalog searches, one track-list check, two searches
  by the words, three looser ones) — hard cap on Discogs
  requests for one scan; when reached, the scan returns what it has.
- `COLLECTION_AGENT_SCAN_TRACKLIST_CHECKS_MAX`, default 1.

A scan whose first search agrees still makes exactly one request, as today.
All requests go through the governed client and the shared rate budget (029).
The free-text rung is skipped when it would repeat the artist + title rung's
words.

## R8 — Digital-only (US3)

**Decision.** A result is digital-only when its format list contains `File`
and none of a short list of physical carriers (`Vinyl`, `CD`, `CDr`,
`Cassette`, `Shellac`, `Lathe Cut`, `Acetate`, `Flexi-disc`, `Box Set`,
`DVD`, `SACD`, `Minidisc`, `Reel-To-Reel`). An unknown format counts as
physical. The flag is exposed on each candidate (`digital_only`) so the app
can say "solo encontré ediciones digitales" (FR-016) and order the editions
sheet (FR-015). Digital-only results are ordered last, not removed.

## R9 — How the response carries this, without touching the tabbed page

**Decision.** All additive (FR-034):

- `Candidate.agreement`: `agrees` | `unverified`; `Candidate.digital_only`.
- `ScanResponse.possibilities`: a list of candidates, separate from
  `candidates`, with `possibilities_kind`: `looser_search` | `label_only`.
- `candidates[0]` keeps 026's meaning — the selected release — and is now
  only ever a result that was not contradicted.

When there are possibilities, `candidates` is empty and `message` is the
existing no-results text. The tabbed page, which is not edited, therefore
shows what it shows today for "no results" and offers its manual search; it
ignores the new field. The new app renders the list.

Possibilities are registered in the session's allowlist and the scan stays
open, exactly like candidates, so `/add`, the duplicate confirmation and the
journal work unchanged. Consequence, accepted: a scan that ends in
possibilities and is abandoned is journaled `skipped` (auto-closed by the
next scan) rather than `no_match`.

## R10 — Showing what was read (US4)

**Finding.** `ScanResponse.evidence_summary.fields` already carries the
values read. Nothing is needed from the server.

**Decision.** The app renders them (artist, title, label, catalog number,
barcode) under Spanish names on the how-to-find card and, collapsed, on the
match card; values over a length cap are cut, track lists and notes are not
shown. "Escribir artista y título" starts from the artist and title read.

## R11 — Reading failures (US5)

**Finding.** `scan/vision.py` raises one `VisionExtractionError` for a
provider failure and for an unusable reply; the server answers 502
`vision_unavailable`, journals nothing, and the app shows a generic line plus
the how-to-find card — two cards.

**Decision.**

- `VisionExtractionError` carries a `kind`: `unavailable` (the service
  refused, was busy, or the request failed), `timeout`, `unusable` (answered,
  not valid evidence after the retry). The kind is derived where the
  exception is caught, from the exception's own type; no provider type is
  imported into the scan package.
- Error codes: `vision_unavailable` (existing), `vision_timeout`,
  `vision_unreadable` (new, additive).
- The failure is journaled: outcome `failed`, a scan id, detail
  `reading: <kind>: <short reason>`. The reason is the exception's message
  cut to a fixed length; the secrets audit already guarantees no key reaches
  an exception message. A superseded failure is not journaled.
- The app shows one card: retry the same photo for `unavailable` and
  `timeout`; take another photo for `unreadable`.

This does not find the cause of the tester's three failures (R1 in the
feedback); it makes the next ones readable.

## R12 — Ownership during a session (I1)

**Finding.** After the first add the snapshot is `stale`, so every later card
says ownership could not be checked.

**Decision.** The scan session remembers whether the snapshot was `complete`
immediately before its first add, and the live-writes marker (028 addendum 4)
as it stood after each of its own adds. The duplicate check trusts "not in
the collection" from a `stale` snapshot when both hold: the snapshot was
complete before this session's first add, and the marker still equals the one
this session last wrote — nobody else has written since. Otherwise it answers
`unknown`, as today. A restart forgets the session and falls back to
`unknown`. The session's own adds are already counted (022, 028 addendum 5).

## R13 — Editions and moved records (US7)

- **Editions.** The app's sheet lists the scan's other candidates together
  with the master's versions. Decision: only versions of the suggestion's
  master are "Otras ediciones"; other candidates of the same search go under
  "Otros resultados", shown only when there are any. The tester's S7 was
  correct as it was (same master on another label); S4 was the defect, and
  with R6 a label-only reading no longer produces a suggestion at all.
- **Moved records.** The v1 chat history's `plan_result` entry gains
  `moved_instance_ids`. The session card hides "Moverlo/Moverlos" for adds
  whose instance was moved, also after a reload.

## R14 — Guidance (US6)

Text only, in the catalog: the greeting gains one sentence on what to
photograph and that the app reads text; the unreadable-photo hint names the
label, the catalog number and the barcode. The hint is shown on the first
failure of a session and not again once a record has been added (FR-028),
tracked in the thread's state.

## R15 — Tests and measurement

- **Recorded fixtures, as text.** The readings in the appendix and the
  Discogs search payloads they produce are captured once (a capture script
  run with the test account) and stored under
  `collection-agent/tests/fixtures/tester_round/`. Tests replay them through
  the real matching code with a fake client. No image of the tester's is
  added to the repository (FR-037).
- **Live checks, not automated:** SC-002/SC-002a (ten fresh conversations per
  question against the default model) and SC-004a (the five frames, three
  runs each) are run from a development session with credentials and recorded
  in the quickstart.
- **Regression on the owner's eval (SC-005).** `eval-run --replay <run>`
  before and after, on the owner's machine, where the dataset lives. Replays
  are deterministic (025), so any hit-to-miss change is attributable.
- **Pre-existing tests that pin the old behavior** are found by running the
  suite after each change; each one changed is listed with its reason
  (SC-009). Expected: the empty-criteria expectation in the filter tests, the
  published API description's snapshot, 026's field-equality test (new
  candidate fields), and tests that assert "first non-empty rung wins" on
  fixtures where the first rung's results contradict the evidence.

## R16 — Not in this feature

| Left out | Why |
|---|---|
| Barcode-only entry, QR decoding | Separate feature; live scanning needs HTTPS (D4) |
| Preferring regular pressings over test pressings / white labels | One case; the person may own the unusual one |
| Spelling correction of the query | Looser searches cover the measured cases without guessing |
| The reading prompt and model | The search must tolerate misreads whatever the model |
| The 429 back-off that never escalates | Recorded in 029; own change, it alters a pinned behavior |
| Editing the tabbed page | Waived by the owner in 030; it keeps its current "no results" path |

## Appendix — the recorded readings

Produced by the production reading (`gpt-4o-mini`) on frames cut from the
tester's recordings, 2026-12-25. `truth` is the Discogs release id of the
record in the frame (two ids where two pressings fit).

| Frame | Run | artist | title | label | catno | truth |
|---|---|---|---|---|---|---|
| note | 1 | Those Norwegians | Da Kingue D'mazda | Paper Rec | 016 | 7903 |
| note | 2, 3 | Those Norwegians | Da Kingpe D'mazda | Paper Rec | 016 | 7903 |
| sticker | 1–3 | Pavel Iuding | Days Gone By | Quality Vibe Records | — | 33811686 |
| back sleeve | 1 | Various Artists | DETROIT ON THE MOVE VOL. 2 | UAR | 020 | 34014507, 34223302 |
| back sleeve | 2 | Various Artists | DETRIOT ON THE MOVE VOL. 2 | UAR | 020 | same |
| back sleeve | 3 | Various Artists | DETROIT ON THE MOVE VOL. 2 | UAR | UAR 020 | same |
| label | 1–3 | — | DETROIT ON THE MOVE VOL. 2 | — | URR 020 | same |
| front | 1 | Marc Houle | BREAKOUT | meant | MEANT 030 | 36334363 |
| front | 2 | Marc Houle | Breakout | Item | MEANT 030 | 36334363 |
| front | 3 | Marc Houle | Breakout | Mean't | 030 | 36334363 |

Tracks read on the back sleeve and the label: "Gari Romalis - Electronix (Im
Ya Dancer)", "Christopher "G-Major" Gillyard - Metro To Downtown", "Chuck
Daniels And Hazmat Live - I Want You", "Max Watts - Velocity".

Controls: catalog DECO002 with artist and title → 11671701; catalog DFTD356
with artist and title → 3643262 / 12979791 / 3782602; catalog QV011 with
title "Continental" (a track), with and without the artist → 10984168.
