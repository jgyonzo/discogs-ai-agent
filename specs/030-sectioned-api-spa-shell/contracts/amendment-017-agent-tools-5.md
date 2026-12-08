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

## Owner replay 3 (2026-12-07) — `filter_records` repairs (both runtimes)

Found in the traces of the owner's phone session; the behavior predates 030
and the terminal chat shared it. Enforced in the tool (013→014 precedent).
Every existing payload is unchanged when none of the cases below applies.

1. **Any-of for a single-valued attribute.** Several `eq`/`in` criteria on
   the same single-valued attribute (`year=2000`, `year=2001`, …) are
   evaluated as any-of instead of AND (which can never match). Each such
   entry of `criteria_applied` gains `"combined": "any-of"`. Multi-valued
   attributes (genre, style, label, artist, format) keep AND.
2. **Partial names.** `AttributeSpec.partial_names` (set on `artist` and
   `label`): an `eq` whose value no record carries exactly is evaluated as a
   folded substring match; `criteria_applied[i].op` reads `"contains"`. An
   exact match anywhere in the collection always wins (no widening).
3. **`criteria_notes`** (list of strings, present only when non-empty):
   says when 1 or 2 happened, and — for a lone `year=<round year>` — how
   many records the decade holds and that "los 2000" names the decade.
4. **Prompt**: the `decade` attribute's registry description says a named
   decade is never a single year; `system.md` says to count with
   `filter_records.count` and never to add up aggregation buckets.

## Owner replay 5 (2026-12-07) — `top_n` gains recency bases

Additive; the three existing bases and their payloads are unchanged.

1. **`top_n.basis`** also accepts `newest` / `oldest` (by release `year`;
   records with no year are excluded and counted in
   `excluded_missing_data`; within one year the copy added last goes first)
   and `recently_added` (by `date_added`, compared as instants — Discogs
   sends local-offset timestamps — most recent first; records with no date
   excluded and counted). Items carry `date_added` verbatim.
2. **`ties_note`** (string, `newest`/`oldest` only, present only when
   records of the last listed year are left out): how many, so the answer
   never presents one of several same-year records as THE newest.
3. **Prompt**: `system.md` names the three bases for "newest / latest /
   último / más nuevo" questions and forbids repeating a tool call with the
   same arguments.
4. **Give-up answer**: `agent.TOOL_BUDGET_REPLY` (text unchanged, now a
   named constant) is reworded by the web API only
   (`api/chat/language.py::plain_reply`) into the reader's language and
   without the internal term, in both the turn's answer and the history.

This closes the recorded `date_added` recency gap (028 live validation,
2026-07-13). No sync is needed: the date is already in every snapshot.

## Owner replay 7 (2026-12-07) — "estos" after a ranking; no invented folder

1. **`top_n` records the session's last listing** (the instance ids of the
   items it returned), like `filter_records` already did, so
   `use_last_listing=true` in `playlist_links` / `media_links` /
   `propose_moves` resolves right after a ranking. Payload unchanged.
2. **`propose_moves.target_folder_name`** description and `system.md` rule 5:
   the destination must be a folder the user named; with none named the
   model asks instead of calling the tool, and never proposes creating a
   folder nobody asked for. Schema unchanged.

## Owner replay 8 (2026-12-08) — a style asked as a genre

`AttributeSpec.sibling` (set on `genre` ↔ `style`): an `eq` whose value no
record carries on the named attribute but some record carries on its
sibling is evaluated on the sibling; `criteria_applied[i].attribute` names
the one really used and `criteria_notes` says so. A value present on the
named attribute, or on neither, is untouched. The `genre` description now
says house/techno/disco/punk are styles.

**Per-turn reminder (web only), same replay.** The transient reminder no
longer asks for the out-of-date caveat on every answer: the app's header
shows that state at all times. The reply mentions it only when the user
asks or when it is the likely reason for the answer (a record not found,
a question about recent additions) — still in everyday words. Caveats
about the answer itself (cut-off list, records left out) are unchanged.

## Owner replay 11 (2026-12-08) — the reply repeated the cards

1. **Per-turn reminder replaces the 028 format reminder** for v1 turns
   (it used to be appended to it). The 028 text invites plain '- ' lists
   and bare URLs, which contradicted "do not enumerate"; the v1 reminder
   now carries its own plain-text rule. The legacy `/api/chat` turns keep
   the 028 reminder unchanged.
2. **`without_listing`** (`api/chat/language.py`, web API only): when a
   turn has a `records` block, reply lines carrying a record page URL are
   dropped — in the turn's answer and in the history. No records block, no
   such line, or nothing left ⇒ the text is untouched. The transcript and
   the model's context keep the original text.
