# Amendment 5 to 017 `agent-tools.md` (030)

*(After 018's deltas 1–5, 019's 6–8, 020's 9–11, 028's 12–15.)*

**Delta 16 — per-turn transient reminder.** The web runtime may attach one
transient system message to a single turn (in addition to the language
reminder and the runtime's standing format reminder). It is sent with every
LLM request of that turn and never persisted. 030 uses it for turns arriving
through `POST /api/chat/v1/messages`: the client renders listed records
itself, so the reply states the criterion and the count and does not
enumerate. Terminal turns and legacy web turns are byte-identical to before.

**Delta 17 — a second producer of move plans.** A `WritePlan` may also be
built by the runtime from the scan session's own journaled additions
(`chat-api-v1.md` §3), in addition to the `propose_moves` tool. It is parked
in the same single pending-plan slot and executed only through the existing
sanctioned gates by the unchanged `execute_plan`. No new gate, no new write
path, no new tool. The folder-resolution rules are shared with
`propose_moves` (one helper); `propose_moves`' payloads are unchanged.

**Delta 18 — parking a runtime-built plan.** `WebChat` exposes one method
to park a `WritePlan` built outside a turn in the pending slot, under the
conversation lock (busy ⇒ refused), expiring any previous pending plan. It
writes nothing and executes nothing.

**Unchanged:** the tool set, every tool's schema and payload, the system
prompt, the write-gate rule (§4).
