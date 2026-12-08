# Parity audit: existing page vs. the new app (030, task T082)

Date: 2026-12-07. Method: every capability of the existing tabbed page
(contracts 022 `scan-api.md` + amendments 1–4, 026, 028 `web-ui-api.md`) was
looked up in the new app's source and tests; then every capability of the
new app was checked against the existing page. "Where" names the test that
exercises it.

## 1. Existing page → new app

| # | Existing capability | In the new app | Where |
|---|---|---|---|
| 1 | Photo from the phone camera → identification | Camera button in the composer | `scan-add.test.tsx` |
| 2 | Selected match with title, year, country, label, catalog number, cover | "Creo que es esta edición" card | `scan-add.test.tsx` |
| 3 | Link to the release page | "Ver en Discogs" on the card and on every edition row | `scan-add`, `editions` |
| 4 | Link to the master page | "Ver todas las ediciones en Discogs" in the editions sheet | `editions.test.tsx` |
| 5 | Alternatives of the same search | Listed in "Otras ediciones", by what differs from the suggestion | `editions.test.tsx` |
| 6 | On-demand "other pressings" (one request per tap) | "Otras ediciones" sheet; fetched on first open | `editions.test.tsx` |
| 7 | "Showing N of T"; all-already-shown vs none-found | Same three messages | `editions.test.tsx` |
| 8 | `more_matches` hint | Line on the card | source (`MatchCard.tsx`) |
| 9 | Manual search by text | "Escribir artista y título" / the composer in search mode | `howtofind.test.tsx` |
| 10 | Duplicate state before adding: owned (copies), added this session, unknown | Ownership line on the card | `scan-add.test.tsx` |
| 11 | Server-enforced duplicate confirmation | Same gate; see difference D2 | `scan-add.test.tsx` |
| 12 | Add to collection | "Agregar a mi colección" | `scan-add.test.tsx` |
| 13 | "None of these" (skip) | "No es este" → "Dejar este disco para después" | `howtofind.test.tsx` |
| 14 | Cancel a card's add-confirm without skipping (022 FR-024) | Not needed: there is no intermediate confirm step to cancel (D1) | — |
| 15 | New scan supersedes the one in flight; late result discarded | Same | `scan-add.test.tsx`, `reducer/scan.test.ts` |
| 16 | New scan auto-closes open cycles | Server behavior, unchanged; counted as "salteado" in a session | `session.test.tsx` |
| 17 | Session log (what was added) | Session card; rebuilt after reload from the session log | `session.test.tsx` |
| 18 | Upload refused: too large / not an image | Own messages | `scan-add.test.tsx`, `guards/errors.test.ts` |
| 19 | Vision / Discogs failure keeps the page usable | Same, with retry and name search | `errors.test.tsx` |
| 20 | Chat: send a message, get the answer | Composer in text mode | `chat.test.tsx` |
| 21 | Chat history after reload | Thread rebuilt from history | `chat.test.tsx` |
| 22 | Busy (409) and failed turn (502) | Own messages; thread stays usable | `chat.test.tsx` |
| 23 | Move plan: propose → confirm / cancel | Plan card with a named confirm button | `plan.test.tsx` |
| 24 | Plan voided by a new message / newer plan / restart | Same | `reducer/chat.test.ts`, `plan.test.tsx` |
| 25 | Per-move results incl. partial failure | Result card, in the app's own words | `plan.test.tsx` |
| 26 | Stale / missing collection notice with a Sync action in chat | Header status + one thread line with the action when needed | `collection.test.tsx` |
| 27 | Collection status (count, when synced, state) | Header, always visible | `collection.test.tsx`, `headerText.test.ts` |
| 28 | Link to the collection on Discogs | Account | `collection.test.tsx` |
| 29 | Start a sync; progress; already-running | Account / thread line; progress in the header | `collection.test.tsx` |
| 30 | Sync hint visible everywhere while it runs; scan and chat stay usable | Header shows "Sincronizando · N de T" | `collection.test.tsx` |
| 31 | Terminal states: complete, partial, failed, changed-during-sync ("sync again") | Header + thread line ("Retomar" / "Sincronizar de nuevo") | `collection.test.tsx` |
| 32 | Play links from chat | Playlist card, one button per part | `chat.test.tsx` |

**Not carried over (findings):**

| # | Existing capability | Status |
|---|---|---|
| F1 | Sync **warnings** text (the list the status endpoint returns) | Not shown. The state they explain (incomplete / changed during sync) is shown in plain words; the raw English warnings are not. Accepted: they are diagnostics; the terminal `status` command and the existing page still show them. |
| F2 | Session log lines for **skipped / not-found** scans, one by one | Only counted ("N salteados"); rows are listed for added records and unrecognized photos. Accepted by the brief's session card. |
| F3 | `--full` sync | Not on the existing page either (terminal only). No gap. |

No capability of the existing page is unreachable in the new app.

## 2. New app → existing page (extras)

Expected extras — the UX brief's stated differences:

| # | New-app capability | Brief |
|---|---|---|
| D1 | One tap to add (no intermediate confirm) | yes |
| D2 | One tap for an extra copy **when the card already showed it is owned**; if it did not, the server's refusal turns the card into the owned state and a second tap is required | yes |
| D3 | Scan sessions: one card, counts, "Terminar" | yes |
| D4 | Answers with record rows and covers; playlist card | yes |
| D5 | Everything in Spanish, no internal terms | yes |
| D6 | "Why this edition" line, only when a value read from the photo backs it | yes |
| D7 | Fixed suggestions on the empty thread and up to two after a list | yes |

Extras beyond presentation, each decided in the spec:

| # | New-app capability | Decision |
|---|---|---|
| E1 | Move the records a session just added, without syncing first | spec clarification (plan built by the server from the session's adds; same confirm gate) |
| E2 | Count of scanned records not synced yet in the header | FR (platform status) |
| E3 | Folder picker for E1 (live folder list) | follows from E1 |

No other extra was found.

## 3. Deviations from the plan recorded during implementation

1. **Startup notice on stderr.** The line saying where the new app is (or
   that it is not built) goes to stderr: the stdout banner is pinned
   byte-for-byte by 029's characterization test, which must pass unmodified.
2. **Unrecognized photo inside a session** becomes a row in the session card
   with "Reintentar" (and counts as skipped) instead of opening the "¿Cómo
   lo buscamos?" card — the session keeps its rhythm. Outside a session the
   card opens as designed.
3. **The move offer does not name a folder** ("Sumaste N discos. ¿Querés
   moverlos a una carpeta?"): the folder is chosen in the picker.
4. **A missing built file answers 404**, not the app shell, so a phone
   holding an older build is told to reload instead of receiving HTML where
   it expected code.
5. **Test files**: the reducer transitions for sessions, "No es este" and
   editions live in `tests/reducer/scan.test.ts`, and those for plans in
   `tests/reducer/chat.test.ts` (tasks named one file each); mock-server
   helpers are `tests/msw/{server,handlers,fixtures}.ts` plus
   `tests/helpers.tsx`.
6. **T083 (accessibility/touch)** was done on source and tests — touch
   minimum enforced by the primitives, labels on icon buttons, focus moved
   into sheets and restored, the app height following the visible area so
   the keyboard does not cover the composer. It was **not** checked on a
   real 390×844 screen; that is part of the owner's checklist (T086).

## 4. Owner replay 1 (2026-12-07, first run on the phone)

| # | What the owner saw | Cause | Fix |
|---|---|---|---|
| 1 | Editions list: rows of different widths, "Ver en Discogs" cut off | The text link wrapped and took a different width on each row | The link is a fixed-size icon (`platform/ui/IconLink`); the description may use two lines; a catalog number Discogs writes as "none" is no longer shown as a difference |
| 2 | Reopening "Otras ediciones" listed one edition, said there were no more, and the button went from (23) to (1) | The app asked again; the server never sends an edition twice for one search (026), so the second answer was empty and replaced the first | Editions are fetched once per search and kept on the card; reopening shows them without a request |
| 3 | A 200-record answer filled the thread | Every row of the block was rendered | A list shows 5 rows and "Ver 20 más"; a playlist shows 3 parts and "Ver las N partes" |
| 4 | Coming back from YouTube, the finished session card was at the bottom | The phone reloaded the page; the rebuilt thread put the conversation first and the session last | Chat history entries carry `at` (chat-api-v1 §2, additive); the rebuilt thread is ordered by time |
| 5 | "Sincronizando · 1 de 5", then a jump to the full count | The first sync phase counts pages of the listing | That phase reads "Sincronizando · buscando tus discos en Discogs…"; only records are counted |

Not changed, recorded: after a completed sync, the next one fetches the
details of every record again (several minutes for ~400) even when one
record was added — behavior of the sync since 017, outside this feature.
Candidates: reuse the details already in the local copy for records that did
not change, or complete a record at add time (the enrich-on-add candidate).

## 5. Owner replay 2 (2026-12-07)

| # | What the owner saw | Cause | Fix |
|---|---|---|---|
| 1 | Editions rows listing the same companies many times, over many lines | Discogs' versions listing names every company involved in one string; the two-line limit was cancelled by a conflicting style | First two label names, once each; two lines at most |
| 2 | A Spanish question answered in English, with the word "stale" | The v1 formatting instruction (English) is the last message of the request, after the agent's language reminder | The language rule is restated as the last paragraph of that instruction, with a plain-words rule (agent-tools delta 16 text; `agent.py` unchanged) |

## 6. Owner replay 3 (2026-12-07) — chat answers (from the session's traces)

Not caused by the new app: the question engine shared with the terminal chat.

| # | Question | What the model did | Fix |
|---|---|---|---|
| 1 | "Cuantos discos de los 2000 tengo" → 16 | filtered `year=2000` (one year) | the decade attribute says a named decade is never a year; a lone round year returns a note with the decade's count |
| 2 | same question → 300 (real: 268) | asked for the per-year breakdown and added 44 buckets itself, wrongly | prompt: count with the filter's `count`, never add buckets |
| 3 | "Cuáles son" / "discos de los 2000" → "no tengo" | sent `year=2000 AND year=2001 AND …` | several values of a single-valued attribute are read as any-of |
| 4 | "discos de Charly" → none | exact artist match | artist and label fall back to a partial match when no exact name exists |

Replayed against the owner's local copy after the fix: the ten-year filter
returns 268, "Charly" returns the Charly Garcia record. Contract:
`contracts/amendment-017-agent-tools-5.md` (owner replay 3).

| 5 | "Muéstrame discos de los 2000" → right records (decade, 268), reply in English | the generic "same language" rule, even stated last, lost to the English instructions and tool result around it | the server guesses the message's language (`api/chat/language.py`, no dependency) and the request's last words name it: "…in SPANISH… Respondé en español."; unsure ⇒ the generic rule |

## 7. Owner replay 4 (2026-12-07) — typing with a suggestion open

| Reported | Cause | Fix |
|---|---|---|
| With a suggested match showing, the question "cuales son mis discos de los 2000?" produced "Leí la foto pero no encontré el disco en Discogs" and the suggestion was gone | FR-022 as written sent ANY typed text to the name search while a match was unresolved; the search superseded the open scan (journaled `skipped`) and found nothing | FR-022 amended: the message field searches only while "¿Cómo lo buscamos?" is open; with a match showing it stays a chat message and the match stays (`features/scan/index.ts`, `howtofind.test.tsx`, `reducer/core.test.ts`) |
| The same card claimed a photo had been read after a typed search | one wording for "nothing found" whatever the source | new reason `searchEmpty`: "Busqué por nombre pero no encontré el disco en Discogs. ¿Cómo lo buscamos?" |
| Header "Sincronizando · leyendo tu colección…" was not understood | wording | "Sincronizando · buscando tus discos en Discogs…" |

## 8. Owner replay 5 (2026-12-07) — "mi disco más nuevo"

| Reported | Cause (from the traces) | Fix |
|---|---|---|
| "Cuál es mi disco más nuevo?" answered "I could not complete that request within the tool budget — please rephrase." | No tool ranks by year or by date added; the model called `top_n most_expensive` eight times and the turn ended on a fixed English sentence | `top_n` bases `newest`, `oldest`, `recently_added`; prompt rule against repeating a call; the fixed sentence reworded for the app in the reader's language (`amendment-017-agent-tools-5.md`, replay 5) |
| Earlier: "el último disco" answered one arbitrary record of 2023, with "1 de 10" under it | same gap (the model filtered a guessed year with `limit=1`); the footer counted matches the answer did not list | same tool fix; footer now reads "Hay N discos más que coinciden y no están en esta lista." / "Mostrando N de T" |

## 9. Owner replay 6 (2026-12-07) — after an add, back to the conversation

| Reported | Cause | Fix |
|---|---|---|
| After ONE scanned record the bottom bar became "Escanear el siguiente" / "Terminar" instead of the chat | FR-024 as designed (UX brief §4.2: the message field is replaced for the whole session) | FR-024 amended: the composer never changes after an add; adds stack in one card until a chat message is sent; the card carries "Moverlo / Moverlos a una carpeta", which opens the folder picker directly (`chat/moveScanned` command, registered by the chat section; no cross-section import). Removed: `SessionComposer`, `finishSession`, the `moveOffer` card and its texts |
| "Dejarlos donde están" for one record | one wording for any count | gone with the offer card; the button is "Moverlo" for one, "Moverlos" for several |

This departs from the UX brief (direction B, journey 2 step 2). The brief
itself is not edited; this section is the record.

| In a session, a 1966 record with no barcode showed "Foto sin reconocer · Reintentar" inside the card and "2 salteados"; no way to search it by name | the deviation recorded in §3 (an unfound photo inside a session was a retryable row) — and the photo HAD been read (artist and title), only Discogs returned nothing (session `20261208-013010Z`, seq 10) | that deviation is withdrawn: an unfound record shows "¿Cómo lo buscamos?" in a session like anywhere (another photo / type artist and title / leave it); it counts as left out only when the person moves on without resolving it |
| After a reload the rebuilt card read "2 agregados · 8 salteados" and had no "Moverlos a una carpeta" | the count was every non-added line of the server's session log (all discarded tries since it started); the button asked once, at first draw, whether the chat section offered the move | the rebuilt card counts adds only, and any card omits "0 salteados"; command availability is observable (`platform/commands.ts::onChange`, `useCommandAvailable`) so a card drawn early gets the button when the section arrives (cause inferred, not reproduced in tests) |

## 10. Owner replay 7 (2026-12-07) — from the traces of J7

| Seen in the traces | Cause | Fix |
|---|---|---|
| "Armar una playlist con estos" right after "mis discos más raros" answered that it could not, blaming an out-of-date collection | `playlist_links(use_last_listing)` found "no previous listing": only `filter_records` recorded one, a `top_n` ranking did not; the model then gave a wrong reason | `top_n` records the listing it returned |
| "Mover estos a una carpeta" proposed creating a folder «Discos Más Raros» nobody asked for (cancelled by the owner; nothing was created — live read) | the model reused the name it had suggested for the playlist | prompt rule 5 + the argument's description: no folder named ⇒ ask |

## 11. Owner replay 8 (2026-12-08) — during the plan-expiry check

| Seen | Cause | Fix |
|---|---|---|
| "¿Cuántos discos de house tengo?" / "¿Y de techno?" answered zero | the model filtered `genre=House`; on Discogs house and techno are styles (genre Electronic) | `filter_records` evaluates the value on the sibling attribute when it exists there and not here, and says so |
| "Mover estos a una carpeta" produced no plan card, so there was nothing to let expire | replay 7's rule working as intended: no folder named ⇒ the chat asks which one. The check's wording must name the folder | none (checklist wording) |
| Every reply ended with "la información está desactualizada, te recomiendo sincronizar" | the per-turn reminder itself asked for it, on top of each tool result's warning | the reminder now says the header already shows it; mention it only when asked or when it explains the answer (a prompt instruction — not verified against the live model) |

## 12. Owner replay 9 (2026-12-08) — add during a sync

| Seen | Cause | Fix |
|---|---|---|
| After a sync with an add in the middle: "La sincronización se cortó en 409 de 409 · Retomar", header "410 discos · sincronización incompleta" | two things in one run: release 96023 could not be read (Discogs throttling after 8 backoffs — scan, chat and sync shared the rate budget) ⇒ the sync ended incomplete; and the add came in meanwhile (an incomplete result stays incomplete, 028 addendum 4). State and header were right; the line's wording was not — nothing was cut | a sync that went through every record and is still incomplete reads "La sincronización llegó al final, pero quedaron discos sin completar. Retomala para terminar." |

## 13. Owner replay 10 (2026-12-08) — the cross-cutting checks on the phone

| Reported | Cause | Fix |
|---|---|---|
| A long question scrolled sideways in a one-line field instead of wrapping | the composer was a single-line input | a field that grows to about five lines, then scrolls; with a keyboard Enter sends and Shift+Enter breaks the line; on a touch screen Enter breaks the line and the button sends; a name search stays one line |
| Opening the keyboard often left the latest messages hidden behind it | the thread only scrolled to the end when an item was added, not when its visible area shrank | the thread keeps the end in view on any resize if the person was reading the end; a place further up is kept (`thread/Thread.tsx::keepBottomOnResize`) |

Checked by tests only — neither was seen on a real screen (T083 note stands).
| "Algunos discos de los 2000": the reply listed ten records with their Discogs links above the same ten cards | two instructions at once: the 028 format reminder ("for lists use '- ' lines, include URLs bare") was sent together with 030's "do not enumerate" | v1 turns send only the app's instruction; and lines carrying a record page URL are removed from the reply when the turn has record cards (enforcement, 013→014 precedent) |

## 14. Owner replay 12 (2026-12-08) — opened from the home screen (iPhone)

| Reported | Cause | Fix |
|---|---|---|
| Suggested name "Colección" | the manifest / Apple title | "Discogs AI" (manifest `name` + `short_name`, Apple title, page title); the in-app header stays "Mi colección" |
| Layout off: a blank band under the composer, the header up against the status bar | `black-translucent` status bar: iOS draws the page under the status bar while reporting a visible height short by it | status-bar style `black` — the page starts below the bar and the reported height is the real one. confirmed by the owner after removing and re-adding the icon (iOS reads these values at install time) |
| No way to reload (no browser bar, pull-to-refresh disabled) | standalone display | Account → "Recargar la app" |
