"""030 T012: structural guards for the sectioned API package.

Each guard was shown red on a seeded violation before commit; the
`TestGuardsDetect` class keeps that demonstration executable.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from collection_agent.tenancy.context import PER_USER_FIELDS

SRC = Path(__file__).resolve().parents[2] / "src" / "collection_agent"
API = SRC / "api"
SECTIONS = ("scan", "chat", "collection")
CORE_PACKAGES = ("scan", "web", "snapshot", "tools", "discogs")


def imported_modules(source: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            found.add(node.module)
    return found


def sections_imported(source: str) -> set[str]:
    out = set()
    for module in imported_modules(source):
        for section in SECTIONS:
            if module == f"collection_agent.api.{section}" or module.startswith(
                f"collection_agent.api.{section}."
            ):
                out.add(section)
    return out


def per_user_reads(source: str) -> set[str]:
    return {
        node.attr
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Attribute) and node.attr in PER_USER_FIELDS
    }


def test_a_section_never_imports_another_section():
    for section in SECTIONS:
        for path in (API / section).rglob("*.py"):
            others = sections_imported(path.read_text()) - {section}
            assert not others, f"{path} imports section(s) {others}"


def test_platform_imports_no_section():
    for path in (API / "platform").rglob("*.py"):
        assert not sections_imported(path.read_text()), path


def test_only_compose_imports_several_sections():
    for path in API.rglob("*.py"):
        if path.name == "compose.py":
            assert sections_imported(path.read_text()) == set(SECTIONS)
            continue
        assert len(sections_imported(path.read_text())) <= 1, path


def test_the_core_never_imports_the_api_package():
    for package in CORE_PACKAGES:
        for path in (SRC / package).rglob("*.py"):
            bad = {
                m for m in imported_modules(path.read_text())
                if m == "collection_agent.api" or m.startswith("collection_agent.api.")
            }
            assert not bad, f"{path} imports {bad}"


def test_the_api_package_reads_no_per_user_settings_field():
    for path in API.rglob("*.py"):
        assert not per_user_reads(path.read_text()), path


def test_no_source_reaches_into_the_other_components_sources():
    pattern = re.compile(r"collection-web/src|collection_web")
    for path in SRC.rglob("*.py"):
        assert not pattern.search(path.read_text()), path


def test_no_route_input_selects_a_user():
    pattern = re.compile(r"\b(user_id|username|user)\s*:\s*(str|int)\b")
    for path in API.rglob("routes.py"):
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and not node.name.startswith("mount_"):
                args = ast.unparse(node.args)
                assert not pattern.search(args), f"{path}:{node.name}({args})"


class TestGuardsDetect:
    def test_cross_section_import(self):
        seeded = "from collection_agent.api.chat.models import RecordRow\n"
        assert sections_imported(seeded) == {"chat"}

    def test_per_user_read(self):
        assert per_user_reads("x = settings.scan_target_folder_id\n") == {
            "scan_target_folder_id"
        }

    def test_api_import_from_core(self):
        assert "collection_agent.api.compose" in imported_modules(
            "from collection_agent.api.compose import mount_sectioned_api\n"
        )
