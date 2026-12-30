"""031 T007/T009: the matching rules, row by row
(contracts/scan-matching.md §1–§5)."""

from __future__ import annotations

import pytest

from collection_agent.scan.matching import (
    Verdict,
    compare,
    is_digital_only,
    is_neutral_artist,
    judge,
    normalize_tokens,
    order_key,
    similarity_to_reading,
    split_result_title,
    tracklist_agrees,
)
from collection_agent.scan.models import ScanEvidence

T = "DETROIT ON THE MOVE VOL. 2"


# --- §1 normalization ---------------------------------------------------------


@pytest.mark.parametrize(
    "value,tokens",
    [
        ("Détroit On The Move", ["detroit", "on", "the", "move"]),
        ("Da Kingue D'mazda", ["da", "kingue", "d", "mazda"]),
        ("Breakout 12”", ["breakout"]),
        ('Breakout 12"', ["breakout"]),
        ("Breakout 7 inch", ["breakout"]),
        ("Smoke EP", ["smoke"]),
        ("EP", ["ep"]),  # nothing else would remain
        ("Vol. 12", ["vol", "12"]),  # a number, not a size
        ("7 Seconds", ["7", "seconds"]),
        ("Various*", ["various"]),
        ("Pavel Iudin (2)", ["pavel", "iudin"]),
        ("Пер Гюнт", ["пер", "гюнт"]),  # other scripts are kept, not emptied
        ("", []),
        (None, []),
        ("  –  ", []),
    ],
)
def test_normalize_tokens(value, tokens):
    assert normalize_tokens(value) == tokens


@pytest.mark.parametrize(
    "full,expected",
    [
        ("Marc Houle - Breakout 12”", ("Marc Houle", "Breakout 12”")),
        ("Various - Detroit On The Move Vol. 2", ("Various", "Detroit On The Move Vol. 2")),
        ("A - B - C", ("A", "B - C")),
        ("Untitled", ("", "Untitled")),
        ("Jay-Z - Hard Knock Life", ("Jay-Z", "Hard Knock Life")),
        (None, ("", "")),
    ],
)
def test_split_result_title(full, expected):
    assert split_result_title(full) == expected


@pytest.mark.parametrize("value", ["Various", "Various Artists", "VA", "V/A", "various*"])
def test_neutral_artists(value):
    assert is_neutral_artist(value)


def test_a_named_artist_is_not_neutral():
    assert not is_neutral_artist("Marc Houle")
    assert not is_neutral_artist(None)


# --- §2 comparing two values --------------------------------------------------


@pytest.mark.parametrize(
    "read,candidate,expected",
    [
        ("BREAKOUT", "Breakout 12”", "agrees"),
        ("Da Kingpe D'mazda", "Da Kingue D'mazda", "agrees"),
        (T, "Detroit On The Move Vol. 2", "agrees"),
        (T, "Detroit On The Move Vol. 3", "contradicts"),
        (T, "Genie In The Jukebox", "contradicts"),
        (T, "Progressiv Attack", "contradicts"),
        ("Breakout", "Was Ist Das", "contradicts"),
        ("Days Gone By", "藝術歌曲民間謌謠", "contradicts"),
        ("Days Gone By", "Пер Гюнт", "contradicts"),
        ("Pavel Iuding", "Pavel Iudin", "agrees"),
        # tolerated differences (FR-008)
        ("smoke", "Smoke EP", "agrees"),
        ("Soho EP", "Soho", "agrees"),
        ("Breakout", "Breakout (Remixes)", "agrees"),
        ("Marc Houle Breakout", "Breakout 12”", "agrees"),
        ("Cafe del Mar", "Café Del Mar", "agrees"),
        # a year or an edition number next to the same volume is not a conflict
        ("Smoke Vol. 2", "Smoke Vol. 2 (2019 Remaster)", "agrees"),
        ("Smoke Vol. 2", "Smoke Vol. 3 (2019 Remaster)", "contradicts"),
        # nothing to compare
        (None, "Breakout", "unclear"),
        ("", "Breakout", "unclear"),
        ("Breakout", "", "unclear"),
        ("Breakout", None, "unclear"),
        # related but neither contained nor close: left open
        ("Days Gone By", "Days Go By Slowly", "unclear"),
    ],
)
def test_compare(read, candidate, expected):
    assert compare(read, candidate) == expected


# --- §3 verdict ----------------------------------------------------------------


def result(title, **extra):
    return {"id": 1, "title": title, **extra}


def test_barcode_is_agreement_by_itself():
    ev = ScanEvidence(title=T, barcode="0123456789012")
    v = judge(ev, result("Someone - Something Else"), rung_kind="barcode")
    assert v == Verdict("agrees", 9, ("barcode",))


@pytest.mark.parametrize(
    "evidence,title,kind,exact,verdict,points,reason",
    [
        # the tester's wrong suggestions
        ({"title": T, "catno": "URR 020"}, "Code-20 - Progressiv Attack",
         "catalog", True, "contradicts", 0, "title"),
        ({"artist": "Various Artists", "title": T, "catno": "UAR 020"},
         "Jerry Hanlon - Genie In The Jukebox", "catalog", False, "contradicts", 0, "title"),
        ({"artist": "Marc Houle", "title": "Breakout", "catno": "MEANT 030"},
         "Marc Houle - Was Ist Das", "catalog", True, "agrees", 1, None),
        # the right records
        ({"artist": "Various Artists", "title": T, "catno": "UAR 020"},
         "Various - Detroit On The Move Vol. 2", "catalog", True, "agrees", 2, None),
        ({"artist": "Marc Houle", "title": "BREAKOUT", "catno": "MEANT 030"},
         "Marc Houle - Breakout 12”", "catalog", False, "agrees", 3, None),
        ({"artist": "Pavel Iuding", "title": "Days Gone By"},
         "Pavel Iudin - Days Gone By", "words", False, "agrees", 3, None),
        # nothing comparable was read
        ({"catno": "DECO002"}, "Someone - Smoke EP", "catalog", True, "unverified", 0, None),
        # a title that agrees keeps a partial catalog hit
        ({"title": "Breakout", "catno": "030"}, "Marc Houle - Breakout 12”",
         "catalog", False, "agrees", 2, None),
        # no title read: an artist alone never rules a result out
        ({"artist": "Marc Houle", "catno": "X 1"}, "Someone Else - Whatever",
         "catalog", True, "unverified", 0, None),
        # a title that is neither close nor far, and another artist: open
        ({"artist": "Marc Houle", "title": "Days Gone By"},
         "Someone Else - Days Go By Slowly", "words", False, "unverified", 0, None),
        # the artist agrees, the "title" read is probably a track
        ({"artist": "Pavel Iudin", "title": "Continental", "catno": "QV011"},
         "Pavel Iudin - Soho EP", "catalog", True, "agrees", 1, None),
        # "Various" on either side settles nothing
        ({"artist": "Various Artists", "title": T}, "Jerry Hanlon - Detroit On The Move Vol. 2",
         "words", False, "agrees", 2, None),
        ({"artist": "Marc Houle", "catno": "X 1"}, "Various - Whatever",
         "catalog", True, "unverified", 0, None),
        # a result with no artist part
        ({"artist": "Marc Houle", "title": "Breakout"}, "Breakout", "words", False,
         "agrees", 2, None),
    ],
)
def test_judge(evidence, title, kind, exact, verdict, points, reason):
    v = judge(ScanEvidence(**evidence), result(title), rung_kind=kind, exact_catno=exact)
    assert (v.verdict, v.points, v.reason) == (verdict, points, reason)


def test_a_partial_catalog_hit_with_nothing_else_agreeing_is_marked():
    """Kept, but never as the suggestion (the ladder shows it behind)."""
    v = judge(ScanEvidence(catno="016"), result("Someone - Something"),
              rung_kind="catalog", exact_catno=False)
    assert (v.verdict, v.partial_catno) == ("unverified", True)
    exact = judge(ScanEvidence(catno="016"), result("Someone - Something"),
                  rung_kind="catalog", exact_catno=True)
    assert (exact.verdict, exact.partial_catno) == ("unverified", False)
    with_title = judge(ScanEvidence(title="Breakout", catno="030"),
                       result("Marc Houle - Breakout 12”"),
                       rung_kind="catalog", exact_catno=False)
    assert (with_title.verdict, with_title.partial_catno) == ("agrees", False)
    words = judge(ScanEvidence(catno="016"), result("Someone - Something"),
                  rung_kind="words")
    assert words.partial_catno is False


def test_the_label_read_as_the_artist_is_not_held_against_the_record():
    """022's finding: the reading sometimes puts the label in `artist`."""
    ev = ScanEvidence(artist="Crosstown Rebels", catno="CRM 045")
    hit = result("Jamie Jones - Summertime", label=["Crosstown Rebels"])
    assert judge(ev, hit, rung_kind="catalog", exact_catno=True).verdict == "unverified"


def test_artist_and_title_read_the_other_way_round_are_the_same_record():
    """Eval image 17859_secondary2: the label prints "Clear" and "Cybotron"
    and the reading took the first for the artist."""
    ev = ScanEvidence(artist="Clear", title="Cybotron", catno="D-216")
    v = judge(ev, result("Cybotron - Clear"), rung_kind="catalog", exact_catno=True)
    assert (v.verdict, v.points, v.basis) == ("agrees", 3, ("title", "artist"))
    # a different record with that catalog number stays ruled out
    assert judge(ev, result("Jerry Hanlon - Genie In The Jukebox"), rung_kind="catalog").contradicted


def test_the_artists_name_read_as_the_title_keeps_the_record():
    """Only one name was read where the title goes, and it is the artist's."""
    ev = ScanEvidence(artist="Fantasy", title="Cybotron", catno="D-216")
    v = judge(ev, result("Cybotron - Clear"), rung_kind="catalog", exact_catno=True)
    assert (v.verdict, v.points, v.basis) == ("agrees", 1, ("artist",))
    alone = judge(ScanEvidence(title="Cybotron"), result("Cybotron - Clear"), rung_kind="words")
    assert (alone.verdict, alone.points) == ("agrees", 1)
    # an artist that names nobody is no one's name read the other way round
    assert judge(ScanEvidence(title="Various"), result("Various - Something"), rung_kind="words").contradicted


def test_the_label_never_decides():
    ev = ScanEvidence(title=T, label="UAR", catno="020")
    hit = result("Jerry Hanlon - Genie In The Jukebox", label=["UAR Productions, Ltd"])
    assert judge(ev, hit, rung_kind="catalog").contradicted


def test_tracklist_agrees():
    ev = ScanEvidence(title="Continental", tracks=["Voyager"])
    assert tracklist_agrees(ev, ["Soho", "Continental (Original Mix)"])
    assert tracklist_agrees(ScanEvidence(tracks=["Voyager"]), ["Voyager"])
    assert not tracklist_agrees(ev, ["Progressiv Attack", "Acid Rain"])
    assert not tracklist_agrees(ev, [])
    assert not tracklist_agrees(ScanEvidence(catno="X"), ["Anything"])


# --- §4 order -------------------------------------------------------------------


def test_order_more_agreement_first_then_exact_catalog_then_physical():
    agrees3 = Verdict("agrees", 3, ("title", "artist"))
    agrees2 = Verdict("agrees", 2, ("title",))
    rows = [
        ("digital exact", order_key(agrees2, exact_catno=True, digital_only=True, index=0)),
        ("partial vinyl", order_key(agrees2, exact_catno=False, digital_only=False, index=1)),
        ("exact vinyl", order_key(agrees2, exact_catno=True, digital_only=False, index=2)),
        ("more agreement", order_key(agrees3, exact_catno=False, digital_only=True, index=3)),
    ]
    assert [name for name, _ in sorted(rows, key=lambda r: r[1])] == [
        "more agreement", "exact vinyl", "digital exact", "partial vinyl",
    ]


def test_order_is_the_searchs_own_on_ties():
    v = Verdict("unverified")
    keys = [order_key(v, exact_catno=True, digital_only=False, index=i) for i in (2, 0, 1)]
    assert sorted(keys) == [keys[1], keys[2], keys[0]]


# --- §5 digital-only ----------------------------------------------------------


@pytest.mark.parametrize(
    "formats,expected",
    [
        (["File", "MP3", "EP"], True),
        (["File", "WAV"], True),
        (["File, FLAC, Album"], True),  # a master version's single string
        (["Vinyl", '12"', "EP"], False),
        (["Vinyl", "File"], False),  # a record sold with a download
        (["CD", "Album"], False),
        (["Hybrid"], False),  # unknown counts as physical
        ([], False),
        (None, False),
    ],
)
def test_is_digital_only(formats, expected):
    assert is_digital_only(formats) is expected


# --- §7 closeness of a looser search's result ---------------------------------


def test_similarity_to_reading_puts_the_near_miss_first():
    ev = ScanEvidence(artist="Pavel Iuding", title="Days Gone By")
    right = similarity_to_reading(ev, result("Pavel Iudin - Days Gone By"))
    same_title = similarity_to_reading(ev, result("Someone Else - Days Gone By"))
    unrelated = similarity_to_reading(ev, result("Someone Else - Other Thing"))
    assert right > same_title > unrelated
