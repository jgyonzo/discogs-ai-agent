"""Platform wire models (data-model §1.2)."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from collection_agent.web.models import SyncStatusView

CollectionState = Literal[
    "current", "pending_changes", "incomplete", "changed_during_sync", "missing"
]


class UserView(BaseModel):
    id: str
    display_name: str
    discogs_username: str | None = None


class MeResponse(BaseModel):
    user: UserView
    sections: list[str] = Field(default_factory=list)
    mode: Literal["local"] = "local"
    api: dict[str, int] = Field(default_factory=dict)


class CollectionStateView(BaseModel):
    state: CollectionState
    record_count: int | None = None
    synced_at: str | None = None
    # adds of this session not yet in the snapshot; None = cannot count
    pending_adds: int | None = None


class PlatformStatusResponse(BaseModel):
    collection: CollectionStateView
    sync: SyncStatusView
