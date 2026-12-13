"""Collection v1 additions (data-model §1.4)."""

from __future__ import annotations

from pydantic import BaseModel, Field


class FolderView(BaseModel):
    folder_id: int
    name: str
    count: int = 0
    is_scan_target: bool = False


class FoldersResponse(BaseModel):
    folders: list[FolderView] = Field(default_factory=list)


class SyncStarted(BaseModel):
    status: str
