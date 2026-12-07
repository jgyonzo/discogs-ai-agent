"""Chat v1 wire models (data-model §1.3): the 028 models plus additive
fields — structured answer blocks and a plan view the client can render
without parsing a display string."""

from __future__ import annotations

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field

from collection_agent.web.models import MoveOutcomeView


class RecordRow(BaseModel):
    instance_id: int
    release_url: str
    title: str
    artists: list[str] = Field(default_factory=list)
    year: int | None = None
    folder_id: int | None = None
    folder: str | None = None
    thumb_url: str | None = None


class RecordsBlock(BaseModel):
    type: Literal["records"] = "records"
    count: int
    truncated: bool = False
    rows: list[RecordRow] = Field(default_factory=list)


class PlaylistLink(BaseModel):
    url: str
    label: str
    video_count: int


class PlaylistSkipped(BaseModel):
    display: str
    reason: str


class PlaylistBlock(BaseModel):
    type: Literal["playlist"] = "playlist"
    name: str | None = None
    links: list[PlaylistLink] = Field(default_factory=list)
    record_count: int = 0
    video_count: int = 0
    skipped: list[PlaylistSkipped] = Field(default_factory=list)


Block = Annotated[Union[RecordsBlock, PlaylistBlock], Field(discriminator="type")]


class PendingPlanV1(BaseModel):
    plan_id: str
    # 028's display string, unchanged (name + " (new)" when created)
    target_folder: str
    move_count: int
    moves: list[str] = Field(default_factory=list)
    # additive: what a client renders from
    target_folder_name: str
    creates_folder: bool = False


class MessageRequest(BaseModel):
    text: str


class MessageResponseV1(BaseModel):
    reply: str
    pending_plan: PendingPlanV1 | None = None
    blocks: list[Block] = Field(default_factory=list)


class PlanResultInfo(BaseModel):
    target_folder: str


class ChatEntryV1(BaseModel):
    kind: Literal["user", "assistant", "error", "plan_result", "plan_cancelled"]
    text: str
    moves: list[MoveOutcomeView] | None = None
    blocks: list[Block] = Field(default_factory=list)
    plan_result: PlanResultInfo | None = None
    # additive: when this entry was first seen (UTC), for ordering
    at: str | None = None


class HistoryResponseV1(BaseModel):
    entries: list[ChatEntryV1] = Field(default_factory=list)
    pending_plan: PendingPlanV1 | None = None
    snapshot_state: str


class PlanFromScansRequest(BaseModel):
    scan_ids: list[str] = Field(min_length=1, max_length=200)
    target_folder_name: str = Field(min_length=1)
    create_if_missing: bool = False


class PlanFromScansResponse(BaseModel):
    pending_plan: PendingPlanV1
    not_found: list[str] = Field(default_factory=list)
