"""The error envelope shared by every sectioned route — the 022/028 shape
(`{"error": {"code", "message"}}`), modeled here so the published API
description can name it."""

from __future__ import annotations

from typing import Any

from fastapi.responses import JSONResponse
from pydantic import BaseModel


class ErrorBody(BaseModel):
    code: str
    message: str


class ErrorEnvelope(BaseModel):
    error: ErrorBody


def error_response(
    status_code: int, code: str, message: str, **extra: Any
) -> JSONResponse:
    body: dict[str, Any] = {"code": code, "message": message}
    body.update(extra)
    return JSONResponse(status_code=status_code, content={"error": body})


def error_responses(*status_codes: int) -> dict[int | str, dict[str, Any]]:
    """`responses=` argument declaring the envelope for each status."""
    return {code: {"model": ErrorEnvelope} for code in status_codes}
