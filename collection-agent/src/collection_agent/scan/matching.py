"""Judging search results against what was read from a photo (031,
contracts/scan-matching.md).

Pure functions over plain values: no I/O, no client, no settings. The
ladder in `scan/search.py` decides what to do with a verdict; this module
only says whether a search result agrees with, contradicts, or cannot be
compared with the reading, and how kept results are ordered.

Nothing here rewrites a Discogs field: matching reads the raw result and
returns a verdict next to it (019/022 verbatim discipline).
"""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass
from typing import Literal

from collection_agent.scan.models import ScanEvidence

# -- domain constants (contract §2, §5; 025 precedent: not settings) --------

#: token-string similarity at or above which two values agree
SIMILARITY_AGREES = 0.80
#: below this similarity AND below the overlap floor, two values contradict
SIMILARITY_CONTRADICTS = 0.50
OVERLAP_CONTRADICTS = 0.34

#: dropped from titles and artists before comparing (kept when nothing else
#: would remain)
FORMAT_WORDS = frozenset({"ep", "lp"})
#: record sizes written as a format marker — 12", 7 inch, 10″
_SIZE_MARKER = re.compile(
    r"(?<![0-9a-z])(?:7|10|12)\s*(?:[\"”“″]|''|-?\s*inch(?:es)?(?![a-z]))"
)
#: Discogs artist disambiguation: "Name (5)", "Name*"
_DISAMBIGUATION = re.compile(r"\(\d+\)|\*")

#: an artist that says nothing about which record this is
NEUTRAL_ARTISTS = frozenset({"various", "various artists", "va", "v a"})

#: carriers that make a release physical even when it also lists files
PHYSICAL_CARRIERS = frozenset(
    {
        "Vinyl", "CD", "CDr", "Cassette", "Shellac", "Lathe Cut", "Acetate",
        "Flexi-disc", "Box Set", "DVD", "SACD", "Minidisc", "Reel-To-Reel",
    }
)

POINTS_TITLE = 2
POINTS_ARTIST = 1
POINTS_BARCODE = 9

Comparison = Literal["agrees", "contradicts", "unclear"]
VerdictKind = Literal["agrees", "unverified", "contradicts"]
RungKind = Literal["barcode", "catalog", "words"]


# -- normalization (contract §1) ---------------------------------------------


def normalize_tokens(value: str | None) -> list[str]:
    """Comparable tokens of a title or an artist name.

    Accents dropped, case folded, size markers and Discogs disambiguation
    removed, every other non-alphanumeric run a separator. Letters of any
    script are kept, so a title in another script compares as different
    rather than as empty."""
    if not value:
        return []
    text = unicodedata.normalize("NFKD", value)
    text = "".join(ch for ch in text if not unicodedata.combining(ch)).casefold()
    text = _SIZE_MARKER.sub(" ", text)
    text = _DISAMBIGUATION.sub(" ", text)
    tokens = "".join(ch if ch.isalnum() else " " for ch in text).split()
    kept = [t for t in tokens if t not in FORMAT_WORDS]
    return kept or tokens


def split_result_title(full: str | None) -> tuple[str, str]:
    """A search result's title is "Artist - Title"; (artist, title). With
    no separator the whole string is the title and the artist is absent."""
    if not full:
        return "", ""
    artist, sep, title = full.partition(" - ")
    return (artist.strip(), title.strip()) if sep else ("", full.strip())


def is_neutral_artist(value: str | None) -> bool:
    return " ".join(normalize_tokens(value)) in NEUTRAL_ARTISTS


# -- comparing two values (contract §2) --------------------------------------


def similarity(read: str | None, candidate: str | None) -> float:
    a, b = normalize_tokens(read), normalize_tokens(candidate)
    if not a or not b:
        return 0.0
    return difflib.SequenceMatcher(None, " ".join(a), " ".join(b)).ratio()


def compare(read: str | None, candidate: str | None) -> Comparison:
    a, b = normalize_tokens(read), normalize_tokens(candidate)
    if not a or not b:
        return "unclear"
    numbers_a = {t for t in a if t.isdigit()}
    numbers_b = {t for t in b if t.isdigit()}
    if numbers_a and numbers_b and not (numbers_a & numbers_b):
        return "contradicts"
    set_a, set_b = set(a), set(b)
    if set_a <= set_b or set_b <= set_a:
        return "agrees"
    ratio = difflib.SequenceMatcher(None, " ".join(a), " ".join(b)).ratio()
    if ratio >= SIMILARITY_AGREES:
        return "agrees"
    overlap = len(set_a & set_b) / len(set_a | set_b)
    if ratio < SIMILARITY_CONTRADICTS and overlap < OVERLAP_CONTRADICTS:
        return "contradicts"
    return "unclear"


# -- digital-only (contract §5) ----------------------------------------------


def is_digital_only(formats: list[str] | None) -> bool:
    """True when the release exists only as files. Entries may be single
    names (search results) or one comma-joined string (master versions)."""
    names = {
        part.strip()
        for entry in formats or []
        for part in str(entry).split(",")
        if part.strip()
    }
    return "File" in names and not (names & PHYSICAL_CARRIERS)


# -- verdict for one search result (contract §3) -----------------------------


@dataclass(frozen=True)
class Verdict:
    verdict: VerdictKind
    points: int = 0
    #: which values decided it: barcode | title | artist | tracks
    basis: tuple[str, ...] = ()
    #: for a contradiction: title
    reason: str | None = None
    #: a catalog number that merely contains the one read, with nothing
    #: else agreeing: noise from Discogs' substring search more often than
    #: not — never the suggestion, shown behind what fits
    partial_catno: bool = False

    @property
    def contradicted(self) -> bool:
        return self.verdict == "contradicts"


def judge(
    evidence: ScanEvidence,
    result: dict,
    *,
    rung_kind: RungKind,
    exact_catno: bool = False,
) -> Verdict:
    """Does this raw search result fit what was read?

    Only a title can make a result a different record: the label never
    decides, and an artist alone never rules a result out (the reading
    puts the label, or one track's artist, in that field often enough).
    An agreeing artist does keep a result whose title differs — on a 12"
    the "title" read is often a track. An artist that names nobody
    ("Various") is not compared. Artist and title read the other way round
    are the same record."""
    if rung_kind == "barcode":
        return Verdict("agrees", POINTS_BARCODE, ("barcode",))

    result_artist, result_title = split_result_title(result.get("title"))
    title = compare(evidence.title, result_title) if evidence.title else "unclear"

    artist: Comparison = "unclear"
    if (
        evidence.artist
        and result_artist
        and not is_neutral_artist(evidence.artist)
        and not is_neutral_artist(result_artist)
    ):
        artist = compare(evidence.artist, result_artist)

    if title == "contradicts" and artist != "agrees":
        # A label prints two names and does not say which is the artist.
        # A "title" that is this release's artist is the same record read
        # the other way round, not a different record.
        if (
            result_artist
            and not is_neutral_artist(result_artist)
            and compare(evidence.title, result_artist) == "agrees"
        ):
            if evidence.artist and compare(evidence.artist, result_title) == "agrees":
                return Verdict(
                    "agrees", POINTS_TITLE + POINTS_ARTIST, ("title", "artist")
                )
            return Verdict("agrees", POINTS_ARTIST, ("artist",))
        return Verdict("contradicts", reason="title")

    points = 0
    basis: list[str] = []
    if title == "agrees":
        points += POINTS_TITLE
        basis.append("title")
    if artist == "agrees":
        points += POINTS_ARTIST
        basis.append("artist")
    return Verdict(
        "agrees" if points else "unverified",
        points,
        tuple(basis),
        partial_catno=rung_kind == "catalog" and not exact_catno and points == 0,
    )


def tracklist_agrees(evidence: ScanEvidence, track_titles: list[str]) -> bool:
    """On a 12" the text read as the title is often a track. True when the
    title or any track read from the photo agrees with a track of the
    release."""
    wanted = [v for v in [evidence.title, *evidence.tracks] if v]
    return any(
        compare(read, track) == "agrees"
        for read in wanted
        for track in track_titles
        if track
    )


RESCUED_BY_TRACKS = Verdict("agrees", POINTS_TITLE, ("tracks",))


# -- ordering (contract §4, §7) ----------------------------------------------


def order_key(
    verdict: Verdict, *, exact_catno: bool, digital_only: bool, index: int
) -> tuple[int, int, int, int]:
    """Sort key of a kept result: more agreement first, then an exact
    catalog match (024), then physical before digital-only, then the
    search's own order."""
    return (-verdict.points, 0 if exact_catno else 1, 1 if digital_only else 0, index)


def similarity_to_text(text: str, result: dict) -> float:
    """How close a result is to a name the person typed: the share of the
    typed words found in the result's artist and title, then how alike the
    two strings are."""
    typed = normalize_tokens(text)
    found = normalize_tokens(str(result.get("title") or "").replace(" - ", " "))
    if not typed or not found:
        return 0.0
    shared = len(set(typed) & set(found)) / len(set(typed))
    return shared + difflib.SequenceMatcher(
        None, " ".join(typed), " ".join(found)
    ).ratio()


def similarity_to_reading(evidence: ScanEvidence, result: dict) -> float:
    """How close a result of a looser search is to what was read: title
    weighted twice the artist."""
    result_artist, result_title = split_result_title(result.get("title"))
    return 2 * similarity(evidence.title, result_title) + similarity(
        evidence.artist, result_artist
    )
