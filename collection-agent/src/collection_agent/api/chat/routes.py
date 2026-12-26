"""Chat section v1 routes (contracts/chat-api-v1.md).

Same conversation, lock, pending plan and gates as the 028 routes — these
call the same `WebChat`. What v1 adds: structured blocks on replies and
history, a plan view a client can render, and a plan built from scans.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import Depends, FastAPI

from collection_agent.api.chat.extras import ThreadExtras
from collection_agent.api.chat.facts import facts_line
from collection_agent.api.chat.from_scans import (
    build_plan,
    resolve_destination,
    resolve_scans,
)
from collection_agent.api.chat.language import language_rule, plain_reply, without_listing
from collection_agent.api.chat.models import (
    ChatEntryV1,
    HistoryResponseV1,
    MessageRequest,
    MessageResponseV1,
    PendingPlanV1,
    PlanFromScansRequest,
    PlanFromScansResponse,
    PlanResultInfo,
)
from collection_agent.api.errors import error_response, error_responses
from collection_agent.api.legacy import legacy_endpoint
from collection_agent.api.platform.capabilities import (
    CapabilityProvider,
    require_section,
)
from collection_agent.models import PlanState
from collection_agent.scan.session import ScanSession
from collection_agent.snapshot.store import SnapshotStore
from collection_agent.web.chat import (
    ChatBusyError,
    PlanGateError,
    TurnFailedError,
    WebChat,
)
from collection_agent.web.models import PlanActionRequest, PlanConfirmResponse

PREFIX = "/api/chat/v1"

# Transient, per turn, never stored (agent-tools delta 16). A formatting
# instruction only — no catalog or attribute prose (Constitution VII(b)).
STRUCTURED_REMINDER = (
    "This answer renders as plain text in a chat bubble: no markdown (no "
    "**bold**, no headings, no tables, no backticks, no [text](url)). "
    "The app shows the records of your last listing, and any play links, as "
    "its own cards right below your reply — cover, title, year, folder and "
    "the link to each record's page. So your text must NOT list the records "
    "(no titles one per line, no bullet list) and must NOT contain any "
    "record URL. In one or two sentences say what the list is "
    "— the criterion you used and how many records it has — and add any "
    "caveat the tool reported about THIS answer (a cut-off list, records "
    "left out for missing data). "
    "The app's header already shows, at all times, whether the collection "
    "data is out of date: do NOT mention that and do NOT recommend syncing "
    "in your reply. The only exceptions: the user asks about it, or it is "
    "the likely reason for this answer (a record they ask for is not found, "
    "or they ask about records added recently) — then say it once, in "
    "everyday words: never 'stale', 'snapshot' or 'partial', but that the "
    "collection data is out of date and can be synced."
)
# The request's LAST words say which language to answer in
# (`language.language_rule`) — after this instruction, which is in English.


def pending_plan_v1(web_chat: WebChat) -> PendingPlanV1 | None:
    view = web_chat.pending_plan_view()
    plan = web_chat.agent.session.pending_plan
    if view is None or plan is None or plan.state != PlanState.PROPOSED:
        return None
    return PendingPlanV1(
        **view.model_dump(),
        target_folder_name=plan.target_folder.name,
        creates_folder=bool(plan.target_folder.create),
    )


def mount_chat(
    app: FastAPI,
    *,
    web_chat: WebChat,
    extras: ThreadExtras,
    store: SnapshotStore,
    scan_session: ScanSession,
    username: str,
    scan_folder_id: int,
    client_factory: Callable[[], Any],
    capabilities: CapabilityProvider,
    collection_facts: Callable[[], Any] | None = None,
) -> None:
    """`collection_facts` returns the platform's collection state — the
    one the header shows; the composition root hands it in."""
    gate = [Depends(require_section("chat", capabilities))]

    def _turn_reminder(text: str) -> str:
        # order matters: the language rule must be the request's last words
        parts = [STRUCTURED_REMINDER]
        if collection_facts is not None:
            try:
                facts = facts_line(collection_facts())
            except Exception:  # the facts are a help, never a reason to fail a turn
                facts = ""
            if facts:
                parts.append(facts)
        parts.append(language_rule(text))
        return "\n\n".join(parts)

    def _busy():
        return error_response(
            409, "chat_busy", "A turn is running — try again when it finishes."
        )

    def messages(req: MessageRequest):
        text = req.text.strip()
        if not text:
            return error_response(400, "empty_message", "Type a message first.")
        extras.begin_turn()
        extras.stamp(len(web_chat.transcript))  # what came before this turn
        try:
            result = web_chat.run_turn(
                text,
                turn_reminder=_turn_reminder(text),
            )
        except ChatBusyError:
            return error_response(
                409,
                "chat_busy",
                "A turn is already being answered — wait for it to finish.",
            )
        except TurnFailedError as exc:
            return error_response(
                502,
                "chat_error",
                f"That turn failed and was not kept: {exc}. Try again.",
            )
        extras.stamp(len(web_chat.transcript))
        blocks = extras.turn_blocks()
        return MessageResponseV1(
            reply=without_listing(plain_reply(result.reply, text), blocks),
            pending_plan=pending_plan_v1(web_chat),
            blocks=blocks,
        )

    def history() -> HistoryResponseV1:
        snap = store.load()
        state = snap.meta.completeness.value if snap else "missing"
        entries = []
        transcript = list(web_chat.transcript)
        extras.stamp(len(transcript))
        asked = ""
        for index, entry in enumerate(transcript):
            if entry.kind == "user":
                asked = entry.text
            target = extras.plan_target_at(index)
            entries.append(
                ChatEntryV1(
                    kind=entry.kind,
                    text=without_listing(
                        plain_reply(entry.text, asked), extras.blocks_at(index)
                    )
                    if entry.kind == "assistant"
                    else entry.text,
                    moves=entry.moves,
                    blocks=extras.blocks_at(index),
                    plan_result=PlanResultInfo(target_folder=target)
                    if target is not None
                    else None,
                    at=extras.seen_at(index),
                )
            )
        return HistoryResponseV1(
            entries=entries,
            pending_plan=pending_plan_v1(web_chat),
            snapshot_state=state,
        )

    def plan_confirm(req: PlanActionRequest):
        # same WebChat call as the 028 route; additionally remembers the
        # destination so history can describe the result without parsing text
        pending = web_chat.agent.session.pending_plan
        bare_name = pending.target_folder.name if pending is not None else None
        try:
            result = web_chat.confirm_plan(req.plan_id)
        except ChatBusyError:
            return _busy()
        except PlanGateError as exc:
            return error_response(409, exc.code, exc.message)
        extras.set_plan_target(
            len(web_chat.transcript) - 1, bare_name or result.target_folder
        )
        extras.stamp(len(web_chat.transcript))
        return result

    def plan_from_scans(req: PlanFromScansRequest):
        moves, not_found = resolve_scans(scan_session, req.scan_ids, scan_folder_id)
        if not moves:
            return error_response(
                409,
                "no_scans_resolved",
                "None of those scans added a record in this session — "
                "nothing to move.",
            )
        try:
            resolution = resolve_destination(
                client_factory, username, req.target_folder_name.strip(),
                req.create_if_missing,
            )
        except Exception as exc:  # live read failed; nothing parked
            return error_response(
                502, "discogs_error", f"Could not read the folders: {exc}"
            )
        if resolution.refusal is not None:
            code = resolution.refusal["error"]
            if code == "folder_not_found":
                return error_response(
                    404,
                    "folder_not_found",
                    "No folder by that name.",
                    existing_folders=resolution.refusal.get("existing_folders", []),
                )
            return error_response(400, code, resolution.refusal.get("detail", code))
        try:
            web_chat.park_plan(build_plan(moves, resolution))
        except ChatBusyError:
            return _busy()
        view = pending_plan_v1(web_chat)
        assert view is not None
        return PlanFromScansResponse(pending_plan=view, not_found=not_found)

    app.add_api_route(
        f"{PREFIX}/messages", messages, methods=["POST"],
        response_model=MessageResponseV1,
        responses=error_responses(400, 403, 409, 502), dependencies=gate,
        tags=["chat"],
    )
    app.add_api_route(
        f"{PREFIX}/history", history, methods=["GET"],
        response_model=HistoryResponseV1, responses=error_responses(403),
        dependencies=gate, tags=["chat"],
    )
    app.add_api_route(
        f"{PREFIX}/plan/confirm", plan_confirm, methods=["POST"],
        response_model=PlanConfirmResponse, responses=error_responses(403, 409),
        dependencies=gate, tags=["chat"],
    )
    app.add_api_route(
        f"{PREFIX}/plan/cancel",
        legacy_endpoint(app, "POST", "/api/chat/plan/cancel"),
        methods=["POST"], responses=error_responses(403, 409),
        dependencies=gate, tags=["chat"],
    )
    app.add_api_route(
        f"{PREFIX}/plan/from-scans", plan_from_scans, methods=["POST"],
        response_model=PlanFromScansResponse,
        responses=error_responses(400, 403, 404, 409, 502), dependencies=gate,
        tags=["chat"],
    )
