"""030 T035 (backend twin): the shared vectors describe `normalize_catno`.
The app runs the same file against its own implementation."""

import json
from pathlib import Path

from collection_agent.scan.search import _is_exact_catno, normalize_catno

VECTORS = json.loads(
    (
        Path(__file__).resolve().parents[2]
        / "contracts"
        / "catno-normalization.vectors.json"
    ).read_text()
)


def test_normalization_vectors():
    assert len(VECTORS["normalize"]) >= 12
    for case in VECTORS["normalize"]:
        assert normalize_catno(case["input"]) == case["normalized"], case


def test_match_vectors():
    for case in VECTORS["matches"]:
        got = _is_exact_catno(
            {"catno": case["candidate"]}, normalize_catno(case["searched"])
        )
        assert got is case["match"], case
