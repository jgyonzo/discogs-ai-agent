"""Record what Discogs answers for the tester-round readings (031 T003).

A development tool: it is not part of the package, nothing under `src/`
imports it, and the test suite never runs it. It makes live, read-only
Discogs requests (searches and release lookups) and writes the trimmed
answers to `tests/fixtures/tester_round/discogs.json`, which the tests
replay.

    cd collection-agent
    PYTHONPATH=. python scripts/capture_tester_round.py

Needs `DISCOGS_USER_TOKEN` in the environment or `.env`. Answers already
recorded are kept and not requested again; pass `--fresh` to start over.
"""

from __future__ import annotations

import json
import sys

from collection_agent.discogs.client import DiscogsClient
from collection_agent.scan import search
from collection_agent.settings import load_settings

from tests.fixtures.tester_round import (
    DISCOGS_PATH,
    RecordingClient,
    load_readings,
)


def main() -> int:
    settings = load_settings()
    store: dict = {}
    if DISCOGS_PATH.exists() and "--fresh" not in sys.argv:
        store = json.loads(DISCOGS_PATH.read_text(encoding="utf-8"))
    before = len(store)
    live = DiscogsClient(settings)
    client = RecordingClient(live, store)
    try:
        for reading in load_readings():
            # every way the scan searches, old and new, so the same file
            # serves the characterization and the corrected behavior
            search.find_candidates(client, settings, reading.evidence)
            find_matches = getattr(search, "find_matches", None)
            if find_matches is not None:
                find_matches(client, settings, reading.evidence)
            print(f"  {reading.id}: {len(store)} answers recorded", flush=True)
    finally:
        live.close()
        DISCOGS_PATH.write_text(
            json.dumps(store, ensure_ascii=False, indent=1, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    print(f"{len(store) - before} new, {len(store)} total -> {DISCOGS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
