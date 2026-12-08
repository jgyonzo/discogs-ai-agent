# Quickstart: Sectioned API and conversation-first collection app (030)

## Run it

```bash
# backend (unchanged command) — serves the existing page at / and, once
# built, the new app at /app/
cd collection-agent && pip install -e '.[dev]'
python -m collection_agent serve            # 0.0.0.0:8022

# new app — build once to have it served by the backend
cd collection-web && npm ci && npm run build   # → collection-web/dist

# new app — development (hot reload; /api proxied to :8022)
cd collection-web && npm run dev               # http://localhost:5173/app/
```

On the phone: `http://<laptop LAN IP>:8022/app/`. The existing page stays at
`http://<laptop LAN IP>:8022/`.

If `collection-web/dist` does not exist, `serve` prints one line saying the
new app is not built; everything else works as before.

## Checks

```bash
cd collection-agent && pytest                  # 805 pre-existing unmodified + new
cd collection-web && npm run check             # typecheck + schema drift + vitest + guards
```

Regenerate the published API description after changing a sectioned route
(the backend test tells you when it is stale):

```bash
cd collection-agent && python -m collection_agent.api.openapi > contracts/collection-api-v1.openapi.json
cd collection-web && npm run gen:api
```

## Owner live-validation checklist (owner-only; fill during validation)

Phone on the home LAN, local mode, new app at `/app/`. This list replaces
028's tab-by-tab list for the new app (FR-053). Record date, server session
id and the records used.

**The ten journeys (SC-001)**

- [x] **J1 — add with one tap.** Scan a record you do not have; add it with
  one tap after the photo. Verify on Discogs and in the session journal.
  *(Owner, 2026-12-07: sessions `20261207-201421Z` (release 36515278) and
  `20261207-203349Z` (release 35588020); both in the collection after the sync.)*
- [x] **J2 — duplicate.** Scan a record you have: the notice ("Ya la tenés ·
  N copia") is visible before deciding; "Agregar otra copia" adds it with
  one tap. Also: a record whose ownership cannot be determined says so.
  *(Owner, 2026-12-07, session `20261208-013010Z`: the notice was seen on an
  owned record before deciding. NOT run on the phone, accepted by the owner
  on the automated tests alone: "Agregar otra copia" (it would create a real
  duplicate on Discogs) and the "cannot be determined" case (needs an
  incomplete local copy).)*
- [x] **J3 — other editions.** From a match, open "Otras ediciones", tell
  the editions apart by what differs, add one that is not the suggestion.
  Check "mostrando N de T" and a row's link to Discogs.
  *(Owner, 2026-12-07, session `20261208-013010Z`: an edition other than the
  suggested one was added — release 35295655, journaled `added`.)*
- [x] **J4 — "No es este".** Reach an outcome through each option: another
  photo; typing artist and title; leaving it for later.
  *(Owner, 2026-12-07, session `20261208-013010Z`: the three options reached
  an outcome. The journal shows the typed search and the explicit skip; the
  "another photo" leg is on the owner's word — its scan was still open.)*
- [x] **J5 — a session of five.** Five scans in a row (camera each time, the
  message field stays), one left out: one session card,
  "4 agregados · 1 salteado". Journal agrees.
  *(Owner, 2026-12-07, session `20261208-013010Z` seq 11–13: run with THREE
  scans instead of five — add, left out, add — one card, "2 agregados ·
  1 salteado". Many adds in one card stay covered by the automated test.)*
- [x] **J6 — move what was scanned.** "Moverlos a una carpeta" on the
  session card *(amended 2026-12-07, was "Terminar" and an offer card)*
  → choose a folder → plan shows the real
  count → nothing moved until "Mover N discos" → result "Moví N de N".
  Verify on Discogs. No sync was needed in between.
  *(Owner, 2026-12-07: releases 15793439 and 27811398 moved from the card's
  button to «brasilera»; confirmed by a live read of Discogs, no sync in
  between.)*
- [x] **J7 — cancel a plan.** Ask to move records, "Cancelar", verify on
  Discogs nothing moved.
  *(Owner, 2026-12-07: a plan for one record into a new folder was
  cancelled; a live read of Discogs shows the record still in its folder
  and no new folder created.)*
- [x] **J8 — ask.** A question whose answer is a set of records: rows with
  title, year, folder (and cover after a sync), each linking to Discogs; the
  reply states the criterion. Ask once in English: the reply is in English.
  *(Owner, 2026-12-07: decade questions with rows and "Ver 20 más", playlist,
  Spanish → English → Spanish; "mi disco más nuevo" after replay 5.)*
- [x] **J9 — status and sync.** Header shows the record count and
  "N sin sincronizar" after J1/J5; sync from Account; header shows progress;
  scan and ask while it runs; header returns to "al día".
  *(Owner, 2026-12-07: sync from Account 405/405, two chat questions and one
  scan answered while it ran, header back to "405 discos · al día".)*
- [x] **J10 — no connection.** Airplane mode, send a message: it stays,
  dimmed, "No se envió: sin conexión", and "Reintentar" on that message
  sends it once the network is back.
  *(Owner, 2026-12-07, on the owner's word — nothing on the server records
  it.)*

**Safety checks carried over from 028 (SC-002)**

- [x] **Busy.** Second device sends a message during a turn → clear busy
  refusal; conversation intact.
  *(Owner, 2026-12-08, on the owner's word — a refused turn leaves no trace
  on the server.)*
- [x] **Plan expiry.** With a plan card showing, send another message → card
  cleared, nothing written; a stale card (second device) is refused.
  *(Owner, 2026-12-08: a plan card was voided by the next message, nothing
  written. The second-device half — confirming a card that went old — was
  NOT run; accepted by the owner on the automated tests.)*
- [x] **Sync single-occupancy.** Tap "Sincronizar" during a sync (second
  device) and ask the chat to sync → "ya hay una en curso" both ways.
  *(Owner, 2026-12-08: the chat refused a second sync while one ran. The
  button half cannot be run by hand — it is disabled while a sync runs,
  on every device; the server's refusal is covered by the automated tests.)*
- [x] **Add mid-sync.** Start a sync, add a record while it runs → the
  header never says "al día" for that run; a second sync brings it current
  and the chat finds the record.
  *(Owner, 2026-12-08, session `20261208-031120Z`: release 8565098 added
  during a sync; that run ended "sincronización incompleta", never "al día"
  (it also had one unreadable release); "Retomar" brought it to 410,
  current, and the chat found the record.)*
- [x] **Reload.** Reload mid-conversation with a pending plan → messages,
  rows and the card return; this session's scanned records show as a session
  card.
  *(Owner, 2026-12-08, on the owner's word.)*
- [ ] **No local copy.** (Optional — NOT run, 2026-12-08; automated tests only.) (Optional; needs moving `data/snapshot.json` aside.)
  The thread says there is no local copy and offers to sync.

**Transversal (SC-003, SC-007)**

- [x] No internal term or error code seen anywhere during the above.
  *(Owner, 2026-12-08 — after the ones found on the way were fixed: "stale",
  "tool budget", parity-audit §5 and §8.)*
- [x] Every button named its action; nothing was written to Discogs without
  a tap on a button naming it.
  *(Owner, 2026-12-08.)*
- [x] From tapping the home-screen icon (or opening the address) to the
  camera being one tap away: under 5 seconds on the LAN (SC-010).
  *(Owner, 2026-12-08.)*
- [x] Usable one-handed, with the keyboard open, and with a long thread
  (do J5 with thirty records at least once — SC-010).
  *(Owner, 2026-12-08, after replay 10: the message field wraps over
  several lines and the thread stays at the end when the keyboard opens.)*

**Home screen (FR-043 — as far as plain HTTP allows)**

- [x] On the phone: add to home screen; own name and icon; opens into the
  thread; camera opens the native capture. Record what the phone allowed
  (standalone window or browser tab).
  *(Owner, 2026-12-08, iPhone: standalone window, name "Discogs AI", layout
  correct after replay 12 (status-bar style) and a reinstall. Whether the
  camera opened the native capture from the installed icon was not
  reported.)*
- [x] On the laptop at `http://localhost:8022/app/`: the on-device shell is
  active; stop the server and reload → "No puedo conectarme con el servidor",
  no collection data; rebuild the app → "Hay una versión nueva · Recargar".
  *(Owner, 2026-12-08: both seen.)*
- Full installed-experience validation on a phone: deferred to D4 (TLS).

**Existing page (SC-004)**

**WAIVED by the owner, 2026-12-08** — "ya no me importa que siga
funcionando": the three checks below were not run. What stands behind
SC-004 is the automated suite only (`test_api_legacy_unchanged.py`,
`test_api_two_views_one_state.py`, `test_api_equivalence.py`, the 805
pre-existing tests unmodified, the 027 packaging guards). Retiring the
tabbed page stays out of scope here; it needs its own decision.

- [ ] One scan-and-add on the existing page at `/`, after everything above.
- [ ] With both open: an add in one shows in the other on refresh.
- [ ] Container: `docker compose --profile collection up collection-agent`
  unchanged — existing page works; `/app/` is not served (by design).
