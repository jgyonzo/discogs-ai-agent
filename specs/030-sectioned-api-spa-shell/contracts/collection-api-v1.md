# Contract: Collection API v1 (030 — NEW; successor of 028 `web-ui-api.md` §3 for new clients)

Base path `/api/collection/v1`. Capability `collection`. Common rules:
`platform-api.md`.

| Route | Is | Differences |
|---|---|---|
| `GET /status` | `GET /api/collection/status` | none (verbatim) |
| `POST /sync` | `POST /api/sync` | none (`202 started` / `409 sync_already_running`) |
| `GET /folders` | — (new) | §1 |

The header and any cross-section view read `GET /api/platform/v1/status`,
not this section. `GET /status` remains the detailed view (snapshot block
incl. folders-as-of-sync and collection value, `collection_url`, sync view).

Sync stays standard-only from the web (028); `--full` remains a terminal
command.

## 1. GET /folders (new)

```json
{"folders": [
  {"folder_id": 1, "name": "Uncategorized", "count": 380, "is_scan_target": true},
  {"folder_id": 8812345, "name": "viaje", "count": 10, "is_scan_target": false}
]}
```

- Live read: one `get_folders` call through the user's governed client
  (shared rate budget). Folder 0 ("All") is omitted — it is not a valid
  destination.
- `is_scan_target` marks the folder scanned records are added to. In D2 it
  is the configured value (read-only; editing arrives in D5).
- `name` is Discogs' own; clients may display folder 1 with a localized
  label.
- `502 discogs_error` on failure.
