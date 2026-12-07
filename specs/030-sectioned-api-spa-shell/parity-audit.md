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
| 5 | "Sincronizando · 1 de 5", then a jump to the full count | The first sync phase counts pages of the listing | That phase reads "Sincronizando · leyendo tu colección…"; only records are counted |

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
