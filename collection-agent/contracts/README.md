# Published contract files

Files in this directory are **published**: other components may read them
(`specs/030-sectioned-api-spa-shell/contracts/web-app.md` §1). Nothing else
under `collection-agent/` may be read from outside the component.

| File | What | Kept true by |
|---|---|---|
| `collection-api-v1.openapi.json` | Machine-readable description of the sectioned API (`/api/{platform,scan,chat,collection}/v1/…`). | `tests/unit/test_api_openapi_snapshot.py` |
| `catno-normalization.vectors.json` | Input → normalized pairs for catalog-number comparison, shared with `collection-web`. | `tests/unit/test_catno_vectors.py` (and the app's own twin test) |

Regenerate the API description after changing any versioned route or model:

```bash
cd collection-agent
python -m collection_agent.api.openapi > contracts/collection-api-v1.openapi.json
```
