# Contract: Platform API v1 (030 — NEW)

Base path `/api/platform/v1`. Shared by all sections, owned by none.
Read-only. Served for the calling user's own context; **no input selects a
user** (029).

## Common rules for every sectioned route (all four contracts)

- **Versioning**: `/api/<section>/v<N>/…`. Within a version, changes are
  additive only (new optional request fields, new response fields, new
  routes, new error codes on new routes). Anything else is a new version of
  that one section; the previous version keeps serving.
- **Error envelope**: `{"error": {"code": str, "message": str}}` — the
  022/028 envelope. `message` is English diagnostic text; clients render
  from `code`.
- **Capability gate**: every route of a section answers
  `403 section_disabled` when that section is not enabled for the user. The
  platform routes are never gated.
- **Sections are independent**: a section's routes never require calling
  another section's. What several sections need is offered here.
- **Published description**: `collection-agent/contracts/collection-api-v1.openapi.json`
  is the machine-readable form of the four contracts, generated from the
  running app and pinned by a test.

## GET /me

```json
{
  "user": {"id": "local", "display_name": "<discogs username>", "discogs_username": "<discogs username>"},
  "sections": ["scan", "chat", "collection"],
  "mode": "local",
  "api": {"scan": 1, "chat": 1, "collection": 1, "platform": 1}
}
```

- `sections` is the single source for both this report and the capability
  gate.
- Later roadmap items add fields (`approval`, `discogs_connection`,
  `usage`); clients must ignore unknown fields.
- Carries no secret and no token.

## GET /status

```json
{
  "collection": {"state": "pending_changes", "record_count": 404, "synced_at": "2026-12-05T18:02:11Z", "pending_adds": 2},
  "sync": {"state": "idle", "phase": null, "done": null, "total": null, "warnings": [], "error": null, "finished_at": "2026-12-05T18:02:11Z"}
}
```

- `collection.state` ∈ `current | pending_changes | incomplete |
  changed_during_sync | missing` — mapping table in `data-model.md` §1.2
  (normative).
- `pending_adds` is `null` whenever the backend cannot count (never a guess);
  `record_count` then equals the snapshot's instance count.
- `sync` is 028's `SyncStatusView`, verbatim.
- Zero Discogs requests. Safe to poll (~2 s while a sync runs, on focus and
  after writes otherwise).
