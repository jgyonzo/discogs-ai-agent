# Amendment: 017 agent-tools contract — deltas 19–22 (031-first-tester-round)

*(After 018's 1–5, 019's 6–8, 020's 9–11, 028's 12–15, 030's 16–18 and its
replay repairs.)* Both runtimes — terminal chat and web chat — get deltas 19
to 21; delta 22 is the web runtime's.

**Delta 19 — `filter_records` lists everything.** `criteria` is optional. An
absent or empty list means every record: `matches` holds the first `limit`
records, `count` is the collection's total, `truncated` says whether the list
was cut, and the note states that the whole collection was listed. The
previous result for an empty list (`count: 0`, "no criteria given") is
withdrawn: it made "how many records do I have" and "list them" answer zero.

**Delta 20 — "everything" is not a folder; a missing folder is not an empty
collection.** A `folder` criterion whose value, normalized, is one of a fixed
set of words meaning all ("all", "todas", "todos", "todo", "toda", "any",
"*", "general") or is the name of the snapshot's catch-all folder is dropped,
with a note saying it was read as the whole collection. A `folder` value that
matches no folder of the snapshot returns `count: 0`, `unknown_folder: true`
and `folders` (the existing names), and a note that the folder does not
exist — the model is to say so and name the folders, not report an empty
collection.

**Delta 21 — an empty local copy that is out of date.** `load_for_serving`
gains a third block beside `sync_required` and `empty_collection`:
`pending_only`, returned when the snapshot holds zero records and is `stale`.
Its detail: the local copy is empty but the collection changed since it was
taken — records were added and are not synced yet; say that, offer to sync,
and do not state that the collection is empty. A zero-record `complete`
snapshot still returns `empty_collection`.

**Delta 22 — collection facts on every web turn.** The per-turn transient
instruction of delta 16 is followed by one line of facts built by the server
from the platform status (`api/platform/status.py`): the number of records in
the synced copy, the number added by scanning and not synced yet (or that it
is unknown), and the state. It is sent with each request of the turn and
never stored. It is the same source the header uses; a count stated by the
chat therefore matches the header's or the answer names the pending records.

Two sentences of the line are load-bearing (live check 2026-12-26, each
added after the model was seen doing the opposite):

- *It is not a listing.* The line says that it lists nothing, that records
  are shown only when a tool listed them in this turn, and that the model
  must never say it listed records without calling the tool. Without it the
  model answered "here is your list" from the total alone and nothing was
  shown (0 of 3).
- *Up to date overrides the conversation.* When nothing is waiting, the line
  says that whatever earlier turns said about records waiting, or about not
  being able to list them, no longer holds. Without it, after a sync the
  model kept answering that the records could not be listed (2 of 5).

The line names no tool, attribute or folder, and uses none of the internal
words (snapshot, stale, partial).

**System prompt, rule 3.** "Never call the same tool twice with the same
arguments" becomes "within one answer". A question asked again later is
looked up again.
