"""031 T010: the matching rules stay a pure module with one home for their
constants."""

from __future__ import annotations

import ast
from pathlib import Path

SRC = Path(__file__).resolve().parents[2] / "src" / "collection_agent"
MATCHING = SRC / "scan" / "matching.py"
ALLOWED_IMPORTS = {
    "__future__", "dataclasses", "difflib", "re", "typing", "unicodedata",
    "collection_agent.scan.models",
}
CONSTANTS = ("SIMILARITY_AGREES", "SIMILARITY_CONTRADICTS", "OVERLAP_CONTRADICTS")


def imported_modules(source: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            found.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            found.add(node.module or "")
    return found


def assigned_constants(source: str) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        targets = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.AnnAssign):
            targets = [node.target]
        for target in targets:
            if isinstance(target, ast.Name) and target.id in CONSTANTS:
                found.add(target.id)
    return found


def test_matching_imports_only_the_standard_library_and_the_scan_models():
    assert imported_modules(MATCHING.read_text(encoding="utf-8")) <= ALLOWED_IMPORTS


def test_the_thresholds_are_defined_in_one_place():
    definers = [
        path.relative_to(SRC).as_posix()
        for path in SRC.rglob("*.py")
        if assigned_constants(path.read_text(encoding="utf-8"))
    ]
    assert definers == ["scan/matching.py"]


def test_the_guards_see_a_violation():
    seeded = "import httpx\nfrom collection_agent.settings import Settings\n"
    assert not imported_modules(seeded) <= ALLOWED_IMPORTS
    assert assigned_constants("SIMILARITY_AGREES = 0.5\n") == {"SIMILARITY_AGREES"}
