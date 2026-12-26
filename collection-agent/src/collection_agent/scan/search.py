"""Evidence -> candidate pipeline (022 T017, FR-004/005/006).

Precision ladder: barcode -> catno(+label) -> artist+title; a lower rung
runs only when higher-precision evidence is absent or returned zero
results. Manual search is the same pipeline entered at the free-text
rung. Every Candidate field is copied VERBATIM from the search result —
absent keys stay absent, nothing is constructed or backfilled from
evidence (019 discipline).

Duplicate status arrives through an injectable checker so US1 works
before the snapshot overlay (US2) lands; the placeholder is an explicit
`unknown`, never a fabricated `not_in_collection` (FR-010).

031 (contracts/scan-matching.md): a search that returns something no
longer ends the ladder by itself. Each result is judged against what was
read (`scan/matching.py`); a catalog search whose results all contradict
the reading counts as empty and the ladder continues; when nothing exact
is left, a few looser searches return *possibilities* — releases to
choose from, never a suggestion.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

from collection_agent.discogs.client import DiscogsError
from collection_agent.scan import matching
from collection_agent.scan.models import Candidate, DuplicateStatus, ScanEvidence
from collection_agent.settings import Settings
from collection_agent.tools.common import master_page_url, release_page_url_for_id

DuplicateChecker = Callable[[int], DuplicateStatus]

# 024 (amendment-022-scan-api §2): separator characters ignored when
# comparing catalog numbers — same character-class discipline as 022's
# barcode-in-catno normalization (FR-019 there)
_CATNO_SEPARATORS = str.maketrans("", "", " -./_")


def normalize_catno(value: str) -> str:
    """Separator-stripped, casefolded catno for exact-match comparison:
    'SUB 15' ≡ 'sub-15' ≡ 'SUB15', while 'SUB 150' stays distinct."""
    return value.translate(_CATNO_SEPARATORS).casefold()


def _is_exact_catno(result: dict, searched_normalized: str) -> bool:
    """True when ANY of the result's (comma-joined) catnos normalizes equal
    to the searched catno; a result with no catno is never exact."""
    raw = result.get("catno")
    if not raw:
        return False
    return any(
        normalize_catno(part) == searched_normalized
        for part in str(raw).split(",")
        if part.strip()
    )


def pending_duplicate_checker(_release_id: int) -> DuplicateStatus:
    return DuplicateStatus(state="unknown", reason="duplicate check pending")


def snapshot_duplicate_checker(store, session) -> DuplicateChecker:
    """Duplicate overlay (US2 T023, FR-009/010): snapshot instance counts +
    this session's adds. Build one per request — it loads the snapshot once.

    Degradation rules (data-model.md): missing/unreadable snapshot ->
    unknown("no snapshot"); presence in ANY snapshot shows its count (plus
    session adds); absence is `not_in_collection` ONLY from a complete
    snapshot — a partial/stale snapshot's absence degrades to unknown,
    never to a false "not in your collection". A release added this
    session is always `in_collection` regardless of snapshot state.

    Copies count each owned copy once (028 replay addendum 5, FR-018): a
    session add whose Discogs `instance_id` is already a snapshot record
    (absorbed by a sync in this same server run) is not counted again.
    Adds with no recorded instance_id — or a session without a log — keep
    the conservative pre-028 sum (may over-count, never under-count).
    """
    from collection_agent.models import Completeness

    snapshot = None
    try:
        snapshot = store.load()
    except Exception:  # unreadable/corrupt file — degrade, never guess
        snapshot = None

    counts: dict[int, int] = {}
    snapshot_instance_ids: set[int] = set()
    completeness = None
    if snapshot is not None:
        completeness = snapshot.meta.completeness
        for record in snapshot.records:
            counts[record.release_id] = counts.get(record.release_id, 0) + 1
            snapshot_instance_ids.add(record.instance_id)

    # FR-018: this run's adds the snapshot already contains, per release
    absorbed: dict[int, int] = {}
    for entry in getattr(session, "log", None) or []:
        if (
            entry.outcome == "added"
            and entry.release_id is not None
            and entry.instance_id is not None
            and entry.instance_id in snapshot_instance_ids
        ):
            absorbed[entry.release_id] = absorbed.get(entry.release_id, 0) + 1

    def check(release_id: int) -> DuplicateStatus:
        session_copies = session.added_release_ids.get(release_id, 0)
        snap_copies = counts.get(release_id, 0)
        if session_copies:
            unsynced = max(session_copies - absorbed.get(release_id, 0), 0)
            return DuplicateStatus(
                state="in_collection",
                copies=snap_copies + unsynced,
                added_this_session=True,
            )
        if snapshot is None:
            return DuplicateStatus(state="unknown", reason="no snapshot")
        if snap_copies:
            reason = (
                None
                if completeness == Completeness.COMPLETE
                else f"count as of last sync (snapshot {completeness.value})"
            )
            return DuplicateStatus(
                state="in_collection", copies=snap_copies, reason=reason
            )
        if completeness == Completeness.COMPLETE:
            return DuplicateStatus(state="not_in_collection")
        return DuplicateStatus(
            state="unknown", reason=f"snapshot {completeness.value}"
        )

    return check


def evidence_rungs(evidence: ScanEvidence) -> list[tuple[str, dict]]:
    """Search params per available evidence, strongest first (FR-004).
    The composed free-text fallback (FR-020) is appended last: it fires
    only when every structured rung is absent or returned zero results."""
    rungs: list[tuple[str, dict]] = []
    if evidence.barcode:
        rungs.append(("barcode", {"barcode": evidence.barcode}))
    if evidence.catno:
        params = {"catno": evidence.catno}
        if evidence.label:
            params["label"] = evidence.label
        rungs.append(("catno", params))
    if evidence.artist and evidence.title:
        # 031: Discogs files compilations under "Various"
        artist = (
            "Various" if matching.is_neutral_artist(evidence.artist) else evidence.artist
        )
        rungs.append(
            ("artist_title", {"artist": artist, "release_title": evidence.title})
        )
    query = compose_query(evidence)
    if query:
        rungs.append(("text", {"q": query}))
    return rungs


def compose_query(evidence: ScanEvidence) -> str | None:
    """FR-020 (addendum 1, live finding F2): one free-text query from the
    partial evidence — artist, title (or the lead track: on 12" singles
    the lead track IS the release title), label. Barcode/catno are left
    out: their structured rungs already ran, and digit runs pollute q=."""
    parts = [
        # 031: "Various Artists" names nobody — it only dilutes the query
        None if matching.is_neutral_artist(evidence.artist) else evidence.artist,
        evidence.title or (evidence.tracks[0] if evidence.tracks else None),
        evidence.label,
    ]
    query = " ".join(p for p in parts if p)
    return query or None


def _candidate_from_result(
    result: dict,
    settings: Settings,
    duplicate_checker: DuplicateChecker,
    agreement: str = "unverified",
) -> Candidate:
    """Verbatim mapping; the only transformation is str() on a numeric year
    (Discogs sends search years as strings; be tolerant, never invent).
    026: plus the two server-built page links (never from the payload —
    tools/common owns the URL shapes; master link iff master_id)."""
    year = result.get("year")
    thumb = result.get("thumb") or result.get("cover_image") or None
    release_id = int(result["id"])
    master_id = int(result["master_id"]) if result.get("master_id") else None
    return Candidate(
        release_id=release_id,
        title=result["title"],
        year=str(year) if year is not None else None,
        country=result.get("country"),
        formats=list(result.get("format") or []),
        labels=list(result.get("label") or []),
        catno=result.get("catno"),
        thumb_url=thumb,
        discogs_uri=result.get("uri"),
        # 031: computed next to the verbatim fields, never instead of them
        agreement=agreement,
        digital_only=matching.is_digital_only(result.get("format")),
        # 024: master_id verbatim; Discogs uses 0/absent for "no master"
        master_id=master_id,
        release_page_url=release_page_url_for_id(settings, release_id),
        master_page_url=(
            master_page_url(settings, master_id) if master_id else None
        ),
        duplicate=duplicate_checker(release_id),
    )


def _run_search(
    client,
    settings: Settings,
    params: dict,
    duplicate_checker: DuplicateChecker,
    per_page: int | None = None,
    exact_catno: str | None = None,
) -> tuple[list[Candidate], bool]:
    payload = client.search_releases(
        {**params, "per_page": per_page or settings.scan_candidates_max, "page": 1}
    )
    results = payload.get("results") or []
    if exact_catno is not None:
        # 024 FR-002: stable partition on the RAW results — exact normalized
        # catno matches first, source order preserved within each group;
        # dedup/cap/verbatim Candidate build below are unchanged. When no
        # exact match exists this is a no-op (byte-identical order).
        searched = normalize_catno(exact_catno)
        results = sorted(
            results, key=lambda r: 0 if _is_exact_catno(r, searched) else 1
        )
    candidates: list[Candidate] = []
    seen: set[int] = set()
    for result in results:
        rid = int(result["id"])
        if rid in seen:
            continue
        seen.add(rid)
        candidates.append(_candidate_from_result(result, settings, duplicate_checker))
        if len(candidates) >= settings.scan_candidates_max:
            break
    total = int(payload.get("pagination", {}).get("items", len(results)))
    more_matches = total > len(candidates)
    return candidates, more_matches


@dataclass
class MatchResult:
    """What one reading led to (031, data-model "Match result")."""

    #: suggestion-grade, ordered; `candidates[0]` is the suggestion (026)
    candidates: list[Candidate] = field(default_factory=list)
    #: releases to choose from, never a suggestion; empty when
    #: `candidates` is not
    possibilities: list[Candidate] = field(default_factory=list)
    possibilities_kind: str | None = None
    more_matches: bool = False
    rungs_tried: list[str] = field(default_factory=list)
    #: for the journal: what each search returned and why results went
    trace: dict = field(default_factory=dict)

    @property
    def offered(self) -> list[Candidate]:
        """Everything the person can pick from."""
        return self.candidates or self.possibilities


class _Budget:
    """Discogs requests one scan may make (contract §9)."""

    def __init__(self, limit: int):
        self.limit = limit
        self.used = 0

    def take(self) -> bool:
        if self.used >= self.limit:
            return False
        self.used += 1
        return True


class _TrackChecker:
    """Before a result is treated as a different record because its title
    differs, compare what was read with the release's own track list
    (contract §3): on a 12" the text read as the title is often a track.
    One verdict per master and per result title, so sibling pressings of a
    rescued release are not judged again."""

    def __init__(self, client, evidence: ScanEvidence, budget: _Budget, limit: int):
        self._client = client
        self._evidence = evidence
        self._budget = budget
        self._left = limit if (evidence.title or evidence.tracks) else 0
        self._known: dict[object, bool] = {}

    def rescues(self, result: dict) -> bool:
        keys = [("title", result.get("title"))]
        if result.get("master_id"):
            keys.append(("master", int(result["master_id"])))
        for key in keys:
            if key in self._known:
                return self._known[key]
        if self._left <= 0 or not self._budget.take():
            return False
        self._left -= 1
        try:
            release = self._client.get_release(int(result["id"]))
        except DiscogsError:
            release = None  # could not look: no rescue, never a scan failure
        titles = [t.get("title", "") for t in (release or {}).get("tracklist") or []]
        verdict = matching.tracklist_agrees(self._evidence, titles)
        for key in keys:
            self._known[key] = verdict
        return verdict


def _rung_kind(rung: str) -> str:
    if rung == "barcode":
        return "barcode"
    return "catalog" if rung.startswith("catno") else "words"


def _ladder(evidence: ScanEvidence) -> list[tuple[str, dict]]:
    """`evidence_rungs` plus the catalog search without the label
    (contract §6): a "label" that is really a fragment of the catalog
    number narrows the search onto unrelated releases."""
    rungs: list[tuple[str, dict]] = []
    for rung, params in evidence_rungs(evidence):
        rungs.append((rung, params))
        if rung == "catno" and "label" in params:
            rungs.append(("catno_no_label", {"catno": params["catno"]}))
    return rungs


def _search(client, params: dict, per_page: int) -> tuple[list[dict], int]:
    """One page of results, de-duplicated by release id, and the total."""
    payload = client.search_releases({**params, "per_page": per_page, "page": 1})
    results: list[dict] = []
    seen: set[int] = set()
    for result in payload.get("results") or []:
        rid = int(result["id"])
        if rid not in seen:
            seen.add(rid)
            results.append(result)
    total = int(payload.get("pagination", {}).get("items", len(results)))
    return results, total


def find_matches(
    client,
    settings: Settings,
    evidence: ScanEvidence,
    duplicate_checker: DuplicateChecker = pending_duplicate_checker,
) -> MatchResult:
    """Walk the ladder, judging every result against the reading
    (contracts/scan-matching.md §3–§9)."""
    cap = settings.scan_candidates_max
    depth = max(settings.scan_catno_search_depth, cap)
    budget = _Budget(settings.scan_search_budget)
    tracks = _TrackChecker(
        client, evidence, budget, settings.scan_tracklist_checks_max
    )
    out = MatchResult()
    rung_traces: list[dict] = []
    #: results of the searches built from the words read that could not be
    #: confirmed — still what Discogs found for those words
    unconfirmed: list[dict] = []
    #: partial catalog hits no search could back up — the last resort
    partial: list[dict] = []

    def finish(source: str) -> MatchResult:
        out.trace = {"requests": budget.used, "rungs": rung_traces, "from": source}
        return out

    def build(result: dict, agreement: str = "unverified") -> Candidate:
        return _candidate_from_result(result, settings, duplicate_checker, agreement)

    if _label_only(evidence):
        # §8: a label names hundreds of records — a list, never a suggestion
        out.rungs_tried.append("text")
        if budget.take():
            results, total = _search(client, {"q": evidence.label}, cap)
            rung_traces.append({"rung": "text", "results": len(results)})
            out.possibilities = [build(r) for r in results[:cap]]
            out.more_matches = total > len(out.possibilities)
            if out.possibilities:
                out.possibilities_kind = "label_only"
                return finish("possibilities")
        return finish("none")

    for rung, params in _ladder(evidence):
        if not budget.take():
            break
        out.rungs_tried.append(rung)
        kind = _rung_kind(rung)
        results, total = _search(
            client, params, depth if kind == "catalog" else cap
        )
        searched = normalize_catno(params["catno"]) if kind == "catalog" else None

        strong: list[tuple[tuple, dict, str]] = []
        #: kept but never first: a partial catalog hit with nothing else
        #: agreeing, or a result of the words read that does not fit them
        behind: list[dict] = []
        dropped: list[tuple[int, dict, str, bool]] = []
        for index, result in enumerate(results):
            exact = searched is not None and _is_exact_catno(result, searched)
            verdict = matching.judge(
                evidence, result, rung_kind=kind, exact_catno=exact
            )
            if verdict.contradicted:
                dropped.append((index, result, verdict.reason, exact))
            elif verdict.partial_catno:
                behind.append(result)
            else:
                strong.append(
                    (_order(verdict, result, exact, index), result, verdict.verdict)
                )

        if not any(agreement == "agrees" for _, _, agreement in strong):
            # nothing fits yet: before treating a result as another record
            # because its title differs, look at its track list — an exact
            # catalog match, or the best of what the words read found
            checkable = [
                item for item in dropped
                if (item[3] if kind == "catalog" else item is dropped[0])
            ]
            for item in checkable:
                index, result, _reason, exact = item
                if tracks.rescues(result):
                    dropped.remove(item)
                    strong.append(
                        (
                            _order(matching.RESCUED_BY_TRACKS, result, exact, index),
                            result,
                            "agrees",
                        )
                    )

        reasons: dict[str, int] = {}
        for _, _, reason, _ in dropped:
            reasons[reason] = reasons.get(reason, 0) + 1
        trace: dict = {"rung": rung, "results": len(results)}
        if strong:
            trace["kept"] = len(strong)
        if behind:
            trace["partial"] = len(behind)
        if reasons:
            # a catalog search drops what contradicts the reading; a search
            # built from the words read keeps it, behind what fits
            trace["discarded" if kind == "catalog" else "unconfirmed"] = reasons
        rung_traces.append(trace)
        if kind == "words":
            behind += [result for _, result, _, _ in dropped]

        if not strong:
            pool = unconfirmed if kind == "words" else partial
            known = {int(r["id"]) for r in pool}
            pool += [r for r in behind if int(r["id"]) not in known]
            continue

        strong.sort(key=lambda item: item[0])
        ordered = [build(result, agreement) for _, result, agreement in strong]
        ordered += [build(result) for result in behind]
        out.candidates = ordered[:cap]
        out.more_matches = len(ordered) > cap or total > len(results)
        return finish("candidates")

    def offer(pool: list[dict]) -> MatchResult:
        out.possibilities = [build(result) for result in pool[:cap]]
        out.possibilities_kind = "looser_search"
        out.more_matches = len(pool) > cap
        return finish("possibilities")

    if unconfirmed:
        return offer(unconfirmed)

    for rung, params in _looser_searches(evidence):
        if not budget.take():
            break
        out.rungs_tried.append(rung)
        results, total = _search(client, params, depth)
        rung_traces.append({"rung": rung, "results": len(results)})
        if not results:
            continue
        results.sort(
            key=lambda r: -matching.similarity_to_reading(evidence, r)
        )
        out.possibilities = [build(result) for result in results[:cap]]
        out.possibilities_kind = "looser_search"
        out.more_matches = total > len(out.possibilities)
        return finish("possibilities")

    if partial:
        return offer(partial)
    return finish("none")


def _order(verdict: matching.Verdict, result: dict, exact: bool, index: int) -> tuple:
    return matching.order_key(
        verdict,
        exact_catno=exact,
        digital_only=matching.is_digital_only(result.get("format")),
        index=index,
    )


def _label_only(evidence: ScanEvidence) -> bool:
    return bool(evidence.label) and not (
        evidence.barcode
        or evidence.catno
        or evidence.title
        or evidence.artist
        or evidence.tracks
    )


def _looser_searches(evidence: ScanEvidence) -> list[tuple[str, dict]]:
    """Contract §7: the same values, fewer at a time. One wrong letter in
    one value must not end the search."""
    rungs: list[tuple[str, dict]] = []
    if evidence.title and evidence.label:
        rungs.append(
            ("title_label", {"release_title": evidence.title, "label": evidence.label})
        )
    if evidence.title:
        rungs.append(("title", {"release_title": evidence.title}))
    if evidence.artist and not matching.is_neutral_artist(evidence.artist):
        rungs.append(("artist", {"artist": evidence.artist}))
    return rungs


def find_candidates(
    client,
    settings: Settings,
    evidence: ScanEvidence,
    duplicate_checker: DuplicateChecker = pending_duplicate_checker,
) -> tuple[list[Candidate], bool, list[str]]:
    """Everything the reading led to that a person could pick:
    (releases offered, more_matches, rungs_tried). The suggestion-grade
    candidates when there are any, otherwise the possibilities — the eval
    measures whether the right record was offered."""
    result = find_matches(client, settings, evidence, duplicate_checker)
    return result.offered, result.more_matches, result.rungs_tried


def candidates_from_versions(
    payload: dict,
    master_id: int,
    settings: Settings,
    duplicate_checker: DuplicateChecker,
    exclude_ids: set[int],
) -> tuple[list[Candidate], int]:
    """Map a GET /masters/{id}/versions payload to candidates (026,
    data-model §2). Verbatim discipline: the only transformations are the
    same ones search tolerates — str() on the year and list-wrapping the
    payload's single format/label strings (never split/parsed). Items whose
    release_id is already registered in the requesting cycle (incl. the
    selected release itself — the list contains it) are dropped, so the
    result is honestly OTHER pressings. Returns (candidates, total) where
    total is pagination.items verbatim (FR-013 honesty)."""
    versions = payload.get("versions") or []
    total = int(payload.get("pagination", {}).get("items", len(versions)))
    candidates: list[Candidate] = []
    seen: set[int] = set(exclude_ids)
    for item in versions:
        release_id = int(item["id"])
        if release_id in seen:
            continue
        seen.add(release_id)
        released = item.get("released")
        fmt = item.get("format")
        label = item.get("label")
        candidates.append(
            Candidate(
                release_id=release_id,
                title=item["title"],
                year=str(released) if released else None,
                country=item.get("country"),
                formats=[fmt] if fmt else [],
                labels=[label] if label else [],
                catno=item.get("catno"),
                thumb_url=item.get("thumb") or None,
                discogs_uri=None,
                digital_only=matching.is_digital_only([fmt] if fmt else []),
                # the requested master, validated server-side against the
                # cycle's own candidates — genuine by construction
                master_id=master_id,
                release_page_url=release_page_url_for_id(settings, release_id),
                master_page_url=master_page_url(settings, master_id),
                duplicate=duplicate_checker(release_id),
            )
        )
    return candidates, total


def find_candidates_text(
    client,
    settings: Settings,
    query: str,
    duplicate_checker: DuplicateChecker = pending_duplicate_checker,
) -> tuple[list[Candidate], bool]:
    """Free-text rung (manual search, FR-012)."""
    return _run_search(client, settings, {"q": query}, duplicate_checker)


#: a looser typed search keeps at least this many words, unless the name
#: has only two (then each word is tried alone)
FEWER_WORDS_MIN = 2


def fewer_words(query: str) -> list[str]:
    """The typed name with words left out, tightest first: one word less
    from the end, one less from the start, two less from the end, …
    Discogs' free-text search needs every word to match, so one word the
    keyboard "corrected" finds nothing (031, FR-021d)."""
    words = query.split()
    if len(words) < 2:
        return []
    if len(words) == 2:
        return [words[0], words[1]]
    out: list[str] = []
    for keep in range(len(words) - 1, FEWER_WORDS_MIN - 1, -1):
        for part in (words[:keep], words[-keep:]):
            text = " ".join(part)
            if text not in out:
                out.append(text)
    return out


def find_matches_text(
    client,
    settings: Settings,
    query: str,
    duplicate_checker: DuplicateChecker = pending_duplicate_checker,
) -> MatchResult:
    """A typed name. The search as typed is unchanged since 022 and its
    results are the candidates. When it finds nothing, the name is searched
    again with fewer of its words, within the scan's budget; the first
    search that finds anything gives the possibilities, closest to what was
    typed first (contract §7a)."""
    budget = _Budget(settings.scan_search_budget)
    budget.take()
    candidates, more = _run_search(client, settings, {"q": query}, duplicate_checker)
    out = MatchResult(candidates=candidates, more_matches=more, rungs_tried=["text"])
    rungs: list[dict] = [{"rung": "text", "results": len(candidates)}]

    def finish(source: str) -> MatchResult:
        out.trace = {"requests": budget.used, "rungs": rungs, "from": source}
        return out

    if candidates:
        return finish("candidates")

    cap = settings.scan_candidates_max
    depth = max(settings.scan_catno_search_depth, cap)
    for text in fewer_words(query):
        if not budget.take():
            break
        results, total = _search(client, {"q": text}, depth)
        rungs.append({"rung": "fewer_words", "q": text, "results": len(results)})
        if not results:
            continue
        results.sort(key=lambda r: -matching.similarity_to_text(query, r))
        out.rungs_tried.append("fewer_words")
        out.possibilities = [
            _candidate_from_result(r, settings, duplicate_checker)
            for r in results[:cap]
        ]
        out.possibilities_kind = "looser_search"
        out.more_matches = total > len(out.possibilities)
        return finish("possibilities")
    return finish("none")
