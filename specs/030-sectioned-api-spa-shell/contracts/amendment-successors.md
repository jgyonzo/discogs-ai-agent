# Successor notes for the existing web contracts (030)

No existing contract is edited. These notes are appended by reference.

- **022 `scan-api.md` (+ amendments 1–4)** — kept verbatim and still
  normative for the unversioned routes and the existing page. For new
  clients its successor is `scan-api-v1.md`, which incorporates it by
  reference with one difference (the skip gate).
- **028 `web-ui-api.md`** — kept verbatim and still normative for the
  unversioned chat/collection/sync routes and the tabbed page. Successors
  for new clients: `chat-api-v1.md`, `collection-api-v1.md`,
  `platform-api.md`.
- **029 `amendment-scope-per-user.md`** — applies unchanged to the sectioned
  routes: every "per process" statement is "per user context".
- **027 `docker-packaging.md`** — unchanged; the image does not contain or
  serve the new app.
- **017 `discogs-consumption.md`** — amended by
  `amendment-017-discogs-consumption-6.md` (one new field consumed, two new
  callers of an existing read; no new endpoint, no new write).
- **Retirement** of the unversioned routes and the existing page is a later
  feature with its own spec.
