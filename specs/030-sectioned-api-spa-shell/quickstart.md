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

- [ ] **J1 — add with one tap.** Scan a record you do not have; add it with
  one tap after the photo. Verify on Discogs and in the session journal.
- [ ] **J2 — duplicate.** Scan a record you have: the notice ("Ya la tenés ·
  N copia") is visible before deciding; "Agregar otra copia" adds it with
  one tap. Also: a record whose ownership cannot be determined says so.
- [ ] **J3 — other editions.** From a match, open "Otras ediciones", tell
  the editions apart by what differs, add one that is not the suggestion.
  Check "mostrando N de T" and a row's link to Discogs.
- [ ] **J4 — "No es este".** Reach an outcome through each option: another
  photo; typing artist and title; leaving it for later.
- [ ] **J5 — a session of five.** Five scans in a row, one left out: one
  session card, "4 agregados · 1 salteado". Journal agrees.
- [ ] **J6 — move what was scanned.** "Terminar" → the app says how many
  were added and offers to move them → choose a folder → plan shows the real
  count → nothing moved until "Mover N discos" → result "Moví N de N".
  Verify on Discogs. No sync was needed in between.
- [ ] **J7 — cancel a plan.** Ask to move records, "Cancelar", verify on
  Discogs nothing moved.
- [ ] **J8 — ask.** A question whose answer is a set of records: rows with
  title, year, folder (and cover after a sync), each linking to Discogs; the
  reply states the criterion. Ask once in English: the reply is in English.
- [ ] **J9 — status and sync.** Header shows the record count and
  "N sin sincronizar" after J1/J5; sync from Account; header shows progress;
  scan and ask while it runs; header returns to "al día".
- [ ] **J10 — no connection.** Airplane mode, send a message: it stays,
  dimmed, "No se envió: sin conexión", and "Reintentar" on that message
  sends it once the network is back.

**Safety checks carried over from 028 (SC-002)**

- [ ] **Busy.** Second device sends a message during a turn → clear busy
  refusal; conversation intact.
- [ ] **Plan expiry.** With a plan card showing, send another message → card
  cleared, nothing written; a stale card (second device) is refused.
- [ ] **Sync single-occupancy.** Tap "Sincronizar" during a sync (second
  device) and ask the chat to sync → "ya hay una en curso" both ways.
- [ ] **Add mid-sync.** Start a sync, add a record while it runs → the
  header never says "al día" for that run; a second sync brings it current
  and the chat finds the record.
- [ ] **Reload.** Reload mid-conversation with a pending plan → messages,
  rows and the card return; this session's scanned records show as a session
  card.
- [ ] **No local copy.** (Optional; needs moving `data/snapshot.json` aside.)
  The thread says there is no local copy and offers to sync.

**Transversal (SC-003, SC-007)**

- [ ] No internal term or error code seen anywhere during the above.
- [ ] Every button named its action; nothing was written to Discogs without
  a tap on a button naming it.
- [ ] From tapping the home-screen icon (or opening the address) to the
  camera being one tap away: under 5 seconds on the LAN (SC-010).
- [ ] Usable one-handed, with the keyboard open, and with a long thread
  (do J5 with thirty records at least once — SC-010).

**Home screen (FR-043 — as far as plain HTTP allows)**

- [ ] On the phone: add to home screen; own name and icon; opens into the
  thread; camera opens the native capture. Record what the phone allowed
  (standalone window or browser tab).
- [ ] On the laptop at `http://localhost:8022/app/`: the on-device shell is
  active; stop the server and reload → "No puedo conectarme con el servidor",
  no collection data; rebuild the app → "Hay una versión nueva · Recargar".
- Full installed-experience validation on a phone: deferred to D4 (TLS).

**Existing page (SC-004)**

- [ ] One scan-and-add on the existing page at `/`, after everything above.
- [ ] With both open: an add in one shows in the other on refresh.
- [ ] Container: `docker compose --profile collection up collection-agent`
  unchanged — existing page works; `/app/` is not served (by design).
