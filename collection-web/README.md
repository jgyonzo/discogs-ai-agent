# collection-web

The phone/browser app of the collection agent: **one conversation thread**
(Spanish) where you scan records, ask about your collection and move records
between folders. A separate component — it talks to `collection-agent` only
through its versioned HTTP API. It holds no secret, stores nothing on the
device and never calls Discogs or YouTube itself.

Design source: `docs/ux/collection_app_ux_brief_d2.md`. Spec, contracts and
the owner's validation checklist: `specs/030-sectioned-api-spa-shell/`.

## Run

```bash
npm install            # or `npm ci`

# served by the backend (how the phone uses it)
npm run build          # → dist/
cd ../collection-agent && python -m collection_agent serve
# phone: http://<laptop LAN IP>:8022/app/

# development, hot reload — /api is proxied to the backend
npm run dev            # http://localhost:5173/app/
# another backend address: COLLECTION_WEB_API_TARGET=http://host:port npm run dev
```

Adding to the home screen works as far as plain HTTP on the LAN allows; the
full installed experience needs HTTPS and arrives with hosting. The app is
fully usable without it.

## Check

```bash
npm run check          # contract drift + typecheck + tests and guards
npm run build
```

- `npm run check:schema` fails when `src/platform/api/schema.d.ts` is not
  what the backend's published API description generates. Fix: `npm run
  gen:api`, then repair whatever stopped type-checking.
- `tests/guards/` pins the structure (below). Each guard also runs against a
  seeded violation, so it cannot pass by never matching.

## What it reads from the backend

Only the two **published** files in `../collection-agent/contracts/`:

| File | Used for |
|---|---|
| `collection-api-v1.openapi.json` | Generating the API types (`npm run gen:api`) |
| `catno-normalization.vectors.json` | Proving the catalog-number comparison matches the backend's (`tests/features/why.test.ts`) |

At run time: only `/api/{platform,scan,chat,collection}/v1/…`.

## Structure

```text
src/
  App.tsx            the only file that knows the sections (lazy imports)
  platform/          API client + generated types, error wording, texts
                     (i18n/es.ts), section registry, commands/events,
                     collection-status store, shell states, home-screen
                     support, UI primitives (ui/)
  thread/            the thread, its reducer, the composer, the header
  account/           the Account screen (filled by the sections)
  features/
    scan/            photo → suggested edition → add; sessions; editions
    chat/            questions, record rows, playlists, move plans
    collection/      header status, sync, Account block
```

Rules (all test-enforced):

- A section imports **only** `platform/` — never another section, never
  `thread/` or `account/`. Sections talk through named events and commands.
- Every text a person reads lives in `platform/i18n/es.ts`; no internal term
  or error code is ever shown. Every API error code has its own wording.
- Buttons and links exist only as `platform/ui/` primitives (44 px minimum
  touch size). Links out are always addresses the server sent.
- No storage on the device, no secrets, no markup injection; the service
  worker caches the app shell only, never an API answer.

## Adding a section

1. Backend: a router under `/api/<name>/v1/…` and its capability
   (`collection-agent`, see its README), then `npm run gen:api`.
2. Create `src/features/<name>/index.ts` exporting a default
   `SectionDefinition` (`platform/model.ts`): its `reducer` and
   `itemRenderers` (item kinds must be unique to the section), and whichever
   optional contributions it needs — `composerActions`, `composer`,
   `submitText`, `greeting`, `headerStatus`, `accountBlocks`, `overlays`,
   `onResume`.
3. Add one lazy loader to `SECTION_LOADERS` in `src/App.tsx`.

The section is loaded only for users whose `/me` lists it; if it fails to
load, the rest of the app keeps working. Nothing else needs editing.

For later platform features there are three unused slots
(`platform/extensions.ts`): a gate that replaces the thread, platform-placed
thread cards, and a mark on the avatar.
