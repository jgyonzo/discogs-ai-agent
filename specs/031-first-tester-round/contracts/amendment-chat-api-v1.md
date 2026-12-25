# Amendment: 030 chat-api-v1 — delta 1 (031-first-tester-round)

Additive.

## 1. `GET /api/chat/v1/history` — moved records

A `plan_result` entry gains:

| Field | Type | Meaning |
|---|---|---|
| `moved_instance_ids` | array of integer | The collection instances that plan moved successfully. Empty when none did. |

The same field is on the response of `POST /api/chat/v1/plan/confirm`. A
client uses it to stop offering a move for records already moved, also after
a reload.

## 2. `POST /api/chat/v1/messages` — behavior

No change to the request or the response. Each turn is now answered with the
collection facts of `amendment-017-agent-tools-6.md` delta 22. The published
answers for an empty or partly synced collection change accordingly (deltas
19–21).
