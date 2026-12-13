"""Section capabilities: ONE provider feeds both the `/me` report and the
route gate, so they cannot disagree (research R3)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Literal, get_args

from fastapi import FastAPI, Request

from collection_agent.api.errors import error_response

SectionId = Literal["scan", "chat", "collection"]
ALL_SECTIONS: tuple[SectionId, ...] = get_args(SectionId)
CapabilityProvider = Callable[[], frozenset[str]]


def all_sections() -> frozenset[str]:
    """Local mode: the implicit user has every section."""
    return frozenset(ALL_SECTIONS)


class SectionDisabled(Exception):
    def __init__(self, section: str):
        super().__init__(section)
        self.section = section


def install_gate(app: FastAPI) -> None:
    """Render a refused section as the standard envelope (403)."""

    def _handler(_request: Request, exc: SectionDisabled):
        return error_response(
            403,
            "section_disabled",
            f"The {exc.section} section is not enabled for this user.",
        )

    app.add_exception_handler(SectionDisabled, _handler)


def require_section(section: str, provider: CapabilityProvider) -> Callable[[], None]:
    """FastAPI dependency: refuse unless `section` is enabled right now."""

    def _dependency() -> None:
        if section not in provider():
            raise SectionDisabled(section)

    return _dependency
