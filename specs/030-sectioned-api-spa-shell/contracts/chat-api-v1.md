# Contract: Chat API v1 (030 — NEW; successor of 028 `web-ui-api.md` §2 for new clients)

Base path `/api/chat/v1`. Capability `chat`. Common rules:
`platform-api.md`.

One conversation per user context, shared with the legacy routes: same
transcript, same busy lock (`409 chat_busy`), same pending plan, same
message-rewind on failure (`502 chat_error`), all as contracted in 028
`web-ui-api.md` §2. This document lists what v1 adds.

| Route | Is | Differences |
|---|---|---|
| `POST /messages` `{text}` | `POST /api/chat` | + `blocks`; structured turn — §1 |
| `GET /history` | `GET /api/chat/history` | + `blocks`, `plan_result`, `at` per entry — §2 |
| `POST /plan/confirm` `{plan_id}` | `POST /api/chat/plan/confirm` | none |
| `POST /plan/cancel` `{plan_id}` | `POST /api/chat/plan/cancel` | none |
| `POST /plan/from-scans` | — (new) | §3 |

## 1. POST /messages

Response: `{"reply": str, "pending_plan": PendingPlan | null, "blocks": Block[]}`.

- `pending_plan` in every v1 response carries two additive fields,
  `target_folder_name` (bare name) and `creates_folder` (bool); the 028
  display string `target_folder` is kept unchanged. Clients render from the
  additive fields.
- `reply` and `pending_plan` have their 028 meaning. `reply` is always
  present and self-sufficient as text.
- The turn carries a transient instruction telling the agent that the client
  renders listed records itself (state the criterion and count; do not
  enumerate). It is sent with the turn and never stored — the 020/028
  transient-reminder pattern. Turns through the legacy route carry no such
  instruction.
- `blocks` (may be empty) are **built by the server from the turn's tool
  results**:
  - `records` — from the last listing result of the turn. `instance_id`,
    `release_url`, `count`, `truncated` verbatim from the tool payload;
    `title`, `artists`, `year`, `folder`, `thumb_url` from the snapshot
    record with that `instance_id`.
  - `playlist` — from a `playlist_links` result: `links[].url`,
    `links[].label`, counts and `skipped[]` verbatim.
- **Invariant (audited by test):** no identifier, link, count or name in a
  block originates from model output.
- A turn with no listing/playlist tool result has `blocks: []`.

Shapes: `data-model.md` §1.3.

## 2. GET /history

028's `HistoryResponse`, each entry additionally carrying `blocks` (as
returned by the turn that produced it; `[]` otherwise) and, for
`kind == "plan_result"`, `plan_result: {"target_folder": str}`. Entry `text`
for non-agent kinds is English diagnostic text; clients render those kinds
from `kind`, `moves` and `plan_result`.

`at` (added 2026-12-07, owner replay): when the server first saw the entry,
UTC `YYYY-MM-DDTHH:MM:SSZ` — the same form as the scan session's `ts`. A
client uses it only to interleave the conversation with what other sections
did when it rebuilds the thread (a finished scan session sits where it
happened, not at the end). Entries of one turn share a time; an entry
written through the unversioned routes gets the time of the next versioned
call. Process-lived, like the transcript; never changes once given.

Blocks are process-lived, like the transcript (a restart starts empty —
unchanged from 028; persistence is roadmap D7).

## 3. POST /plan/from-scans (new)

Builds a move plan for records added by scanning in the current session,
without requiring a sync.

Request: `{"scan_ids": [str, …], "target_folder_name": str, "create_if_missing": false}`

Response `200`: `{"pending_plan": PendingPlan, "not_found": [str, …]}`

Rules:

1. Each `scan_id` is resolved against the server's own session log. Only
   outcomes `added` resolve; each contributes the `instance_id`,
   `release_id` and title **the server journaled**. Everything else is
   listed in `not_found`. The request cannot supply instance ids, release
   ids, titles or source folders.
2. The destination is resolved live with `propose_moves`' rules:
   case-folded name match; folder 0 ⇒ `400 invalid_target_folder`; unknown
   name without `create_if_missing` ⇒ `404 folder_not_found` (+
   `existing_folders`); with it ⇒ a plan that creates the folder at
   execution.
3. The plan is parked as the user's single pending plan, expiring any
   previous one — exactly as a `propose_moves` plan. It is confirmed or
   cancelled through `/plan/confirm` and `/plan/cancel`; it expires on a new
   message and on restart (028 rules).
4. Nothing is written to Discogs by this route. Execution is the unchanged
   `execute_plan`: per-move live re-validation, per-move results.
5. Refusals: `409 chat_busy` (a turn or plan action is running);
   `409 no_scans_resolved` (no id resolved); `502 discogs_error` (the live
   folder read failed; no plan parked).
6. Discogs cost: one `get_folders` read. No LLM call.

No transcript entry is written for the proposal: a reload shows the pending
card through `pending_plan` in `GET /history`, exactly as for a
`propose_moves` plan. Confirm and cancel write their usual entries.
