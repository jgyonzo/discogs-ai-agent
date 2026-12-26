"""Ask the live model the questions the first tester asked (031 T019).

A development tool: not part of the package, nothing under `src/` imports
it, and the test suite never runs it. It makes real, billable model calls;
Discogs is a fake and nothing is written outside a temporary directory.

    cd collection-agent
    PYTHONPATH=. python scripts/check_chat_counts.py [runs=10]

Needs `OPENAI_API_KEY`. Each question is asked in fresh conversations
through the app's own chat route, so the model receives exactly what it
receives in the app. Prints one line per question and every reply that did
not pass.

  A  a synced collection of 12 records:
       "¿Cuántos discos tengo?"        the reply states 12
       "Dame lista"                    the records shown are all 12
       "Mostrame todos mis discos"     the records shown are all 12
  B  the tester's sequence, one conversation: an empty synced copy, three
     records scanned in, then
       "¿Cuántos discos tengo?"        states 3, does not say empty
       "Dame lista"                    says they wait for a sync, not "none"
       (a sync runs) "¿Cuántos discos tengo?"   states 3
       "Dame lista"                    the records shown are all 3
"""

from __future__ import annotations

import re
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from collection_agent.cli import _build_llm_client
from collection_agent.settings import load_settings

from tests.conftest import make_record, make_snapshot
from tests.fixtures.sectioned import make_sectioned

MESSAGES = "/api/chat/v1/messages"
TOTAL = 12
WORDS = {3: "tres", 12: "doce"}
# the reply claims the collection has no records (not: "the synced copy has
# none and 3 are waiting", nor "no records were added since")
EMPTY = re.compile(
    r"(tienes|ten[eé]s|hay|contiene)\s+(0|cero)\s+(discos|registros)"
    r"|no\s+(tienes|ten[eé]s)\s+(ning[uú]n\s+)?(discos?|registros?)"
    r"|(tu|la)\s+colecci[oó]n\s+est[aá]\s+vac[ií]a",
    re.IGNORECASE,
)


def collection(n: int):
    genres = ["Electronic", "Jazz", "Rock"]
    return make_snapshot([
        make_record(
            100 + i, release_id=1000 + i, title=f"Record {i}", artist=f"Artist {i % 5}",
            year=1990 + i, genres=[genres[i % 3]], folder_id=1 if i % 2 else 3,
        )
        for i in range(1, n + 1)
    ])


def app_for(settings, llm, snapshot, index: int, root: Path):
    own = settings.model_copy(update={
        "snapshot_path": root / str(index) / "snapshot.json",
        "scan_journal_dir": root / str(index) / "scan-sessions",
    })
    sx = make_sectioned(own, snapshot=snapshot)
    sx.web_chat.agent.llm = llm
    return sx


def ask(sx, text: str) -> dict:
    resp = sx.client.post(MESSAGES, json={"text": text})
    if resp.status_code != 200:
        return {"reply": f"<HTTP {resp.status_code}: {resp.text[:200]}>", "blocks": []}
    return resp.json()


def states(body: dict, n: int) -> bool:
    reply = body["reply"]
    return bool(re.search(rf"(?<![\d.,]){n}(?![\d.,]\d)", reply)) or WORDS[n] in reply.lower()


def shows_all(body: dict, n: int) -> bool:
    return any(b["type"] == "records" and b["count"] == n for b in body["blocks"])


def says_empty(body: dict) -> bool:
    return bool(EMPTY.search(body["reply"]))


def scan_in(sx, count: int) -> None:
    for _ in range(count):
        scan_id = sx.client.get("/api/scan/v1/search", params={"q": "x"}).json()["scan_id"]
        sx.client.post("/api/scan/v1/add", json={
            "scan_id": scan_id, "release_id": 303, "confirm_duplicate": True,
        })


def scenario_a(settings, llm, question, check, index, root):
    sx = app_for(settings, llm, collection(TOTAL), index, root)
    body = ask(sx, question)
    return [(question, check(body, TOTAL) and not says_empty(body), body)]


def scenario_b(settings, llm, index, root):
    sx = app_for(settings, llm, make_snapshot([]), index, root)
    scan_in(sx, 3)
    out = []
    body = ask(sx, "¿Cuántos discos tengo?")
    out.append(("B1 count, 3 waiting", states(body, 3) and not says_empty(body), body))
    body = ask(sx, "Dame lista")
    waiting = re.search(r"sincroniz|sync", body["reply"], re.IGNORECASE) is not None
    out.append(("B2 list, 3 waiting", waiting and not says_empty(body), body))
    sx.store.save(collection(3))  # what a sync leaves
    body = ask(sx, "¿Cuántos discos tengo?")
    out.append(("B3 count after the sync", states(body, 3) and not says_empty(body), body))
    body = ask(sx, "Dame lista")
    out.append(("B4 list after the sync", shows_all(body, 3), body))
    return out


def main() -> int:
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 10
    settings = load_settings()
    llm = _build_llm_client(settings)
    jobs = []
    with tempfile.TemporaryDirectory() as tmp, ThreadPoolExecutor(max_workers=6) as pool:
        root = Path(tmp)
        index = 0
        for question, check in (
            ("¿Cuántos discos tengo?", states),
            ("Dame lista", shows_all),
            ("Mostrame todos mis discos", shows_all),
        ):
            for _ in range(runs):
                index += 1
                jobs.append(pool.submit(scenario_a, settings, llm, question, check, index, root))
        for _ in range(runs):
            index += 1
            jobs.append(pool.submit(scenario_b, settings, llm, index, root))
        results = [row for job in jobs for row in job.result()]

    table: dict[str, list] = {}
    for name, passed, body in results:
        table.setdefault(name, []).append((passed, body))
    print(f"model: {settings.collection_agent_model} · runs per question: {runs}\n")
    failed = 0
    for name, rows in table.items():
        ok = sum(1 for passed, _ in rows if passed)
        failed += len(rows) - ok
        print(f"  {ok:>2}/{len(rows)}  {name}")
    for name, rows in table.items():
        for passed, body in rows:
            if not passed:
                blocks = [(b["type"], b.get("count")) for b in body["blocks"]]
                print(f"\n--- not passed: {name}  blocks={blocks}\n{body['reply']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
