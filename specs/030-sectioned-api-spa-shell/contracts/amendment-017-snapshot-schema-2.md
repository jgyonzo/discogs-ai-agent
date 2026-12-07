# Amendment 2 to 017 `snapshot-schema.md` (030)

*(Amendment 1 = 028's live-writes marker.)*

**Delta 3 — optional `thumb_url` on a record.**

`CollectionRecord` gains `thumb_url: string | null` (default `null`), filled
by the **instance pass** from `basic_information.thumb` of the collection
listing item (empty ⇒ `null`). It is a URL only; no image is downloaded or
stored.

- Additive and optional: snapshots written before 030 are valid and load
  with `thumb_url = null` on every record. No migration, no re-sync
  required; the field fills on the next sync of any kind.
- No new request, no new sync phase, no change to completeness states,
  journal, or the live-writes marker.
- Not a registry attribute: it is not filterable or aggregable and does not
  appear in tool payloads or the system prompt. Its only consumer is the
  chat `records` block (`chat-api-v1.md` §1).
