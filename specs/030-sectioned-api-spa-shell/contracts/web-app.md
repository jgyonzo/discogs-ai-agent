# Contract: The `collection-web` component and how it is hosted (030 — NEW)

## 1. Component boundary (Constitution Principle VI)

- `collection-web/` is a top-level component with its own dependency
  manifest (`package.json` + lockfile). It imports no code from any other
  component, and no other component imports from it.
- Its only inputs from `collection-agent` are published contract files:
  `collection-agent/contracts/collection-api-v1.openapi.json` (types are
  generated from it) and `collection-agent/contracts/catno-normalization.vectors.json`
  (shared test vectors).
- At run time it calls **only** `/api/platform/v1/…`, `/api/scan/v1/…`,
  `/api/chat/v1/…`, `/api/collection/v1/…`. Never the unversioned routes.
- `collection-agent` reads only the app's **build output directory**, named
  by configuration.

## 2. Hosting

- Setting `COLLECTION_AGENT_WEB_APP_DIR` (default
  `<repo>/collection-web/dist`).
- If `<dir>/index.html` exists, the server serves the app at `/app/`:
  static files as-is; any other path under `/app/` returns `index.html`.
  `index.html`, `manifest.webmanifest` and the service worker are served
  `Cache-Control: no-cache`; content-hashed assets are served immutable.
- If it does not exist, nothing is mounted, `/app/…` answers `404`, and the
  `serve` startup banner prints one line: the new app is not built and how
  to build it. Every other behavior is unchanged.
- `/` keeps serving the existing page. The container image does not contain
  the app (packaging is roadmap D4).

## 3. Installed experience

- Manifest: `start_url` and `scope` `/app/`, `display: standalone`, name,
  short name, icons.
- Service worker: precaches the app shell only. No runtime caching; no
  request under `/api/` is ever cached or served from cache.
- With no service worker (plain-HTTP origin on a phone) the app is fully
  functional as an ordinary page.
- Update: a waiting new version is announced in the shell with a reload
  action; a failed chunk load shows "recargá para actualizar".

## 4. Interface obligations (normative for the app, checked by its guards)

- One thread; no tabs; Account behind the avatar.
- Every user-visible string comes from the catalog (`platform/i18n/es.ts`);
  no banned internal term in it; server `message` strings are never shown.
- Every Discogs link is rendered from a backend field; the app contains no
  Discogs host and builds no Discogs URL.
- No secret in source or build output.
- Interactive elements are the platform touch primitives (min 44 × 44 px).
- Backend text is rendered as text (no HTML injection sink).
- Features import only `platform/`; `thread/` and `account/` reach features
  only through the section registry.
- A write to Discogs is requested only from a handler bound to a control
  whose label names the write (`Agregar…`, `Mover N discos`).

## 5. UX source

`docs/ux/collection_app_ux_brief_d2.md`, screens B1–B7 in
`docs/ux/screens/`, and the state machine in
`docs/ux/reference/prototype.dc.html`. Visual values are provisional and
live in one tokens file.
