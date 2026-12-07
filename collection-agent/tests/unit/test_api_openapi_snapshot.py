"""030 T015: the published API description is what the app serves."""

import json

from collection_agent.api.openapi import PUBLISHED_PATH, VERSIONED, render

REGENERATE = (
    "the sectioned API changed — regenerate the published description:\n"
    "  cd collection-agent && python -m collection_agent.api.openapi "
    "> contracts/collection-api-v1.openapi.json\n"
    "then run `npm run gen:api` in collection-web/"
)


def test_published_file_matches_the_app():
    assert PUBLISHED_PATH.read_text() == render(), REGENERATE


def test_it_describes_only_versioned_routes_and_all_four_areas():
    doc = json.loads(PUBLISHED_PATH.read_text())
    assert all(VERSIONED.match(path) for path in doc["paths"])
    areas = {path.split("/")[2] for path in doc["paths"]}
    assert areas == {"platform", "scan", "chat", "collection"}
    assert len(doc["paths"]) == 16


def test_every_gated_route_declares_the_error_envelope():
    doc = json.loads(PUBLISHED_PATH.read_text())
    for path, item in doc["paths"].items():
        if path.startswith("/api/platform/"):
            continue
        for operation in item.values():
            ref = operation["responses"]["403"]["content"]["application/json"]["schema"]
            assert ref == {"$ref": "#/components/schemas/ErrorEnvelope"}, path
