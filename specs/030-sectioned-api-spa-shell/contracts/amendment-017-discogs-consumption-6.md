# Amendment 6 to 017 `discogs-consumption.md` (030)

*(After 022's 1, 023's 2, 024's 3, 026's 4, 029's 5.)*

- **New field consumed** on the already-contracted collection listing
  (`GET /users/{username}/collection/folders/0/releases`):
  `basic_information.thumb` → `CollectionRecord.thumb_url`. No new request.
- **New callers of an already-contracted read**: `GET
  /users/{username}/collection/folders` (`get_folders`) is additionally
  called by `GET /api/collection/v1/folders` (one request per call, on
  demand) and by `POST /api/chat/v1/plan/from-scans` (one request per plan).
  Both go through the user's governed client and the shared rate budget.
- **Zero new endpoints. Zero new writes.** Moves planned from scans execute
  through the already-contracted move call (§4), unchanged.
