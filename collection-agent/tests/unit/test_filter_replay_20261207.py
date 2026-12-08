"""Owner replay 2026-12-07 (traces of the phone session): four ways a plain
question about the collection got a wrong answer, each repaired in the
tool rather than by prompt steering alone.

  "Cuantos discos de los 2000 tengo" → year=2000 (16) or a hand-made sum (300)
  "Cuáles son"  → year=2000 AND year=2001 AND … (0 records, "no tengo")
  "discos de Charly" → artist eq "Charly" (0; the record is by Charly Garcia)
"""

from collection_agent.agent import AgentSession, render_system_prompt
from collection_agent.registry import build_registry
from collection_agent.tools.browse import FilterArgs, make_browse_tools

from tests.conftest import make_record, make_snapshot

RECORDS = [
    make_record(1, title="Parte De La Religion", artist="Charly Garcia", year=2015, genres=["Rock"]),
    make_record(2, title="Giros", artist="Fito Páez", year=2000, genres=["Rock"]),
    make_record(3, title="Alcachofa", artist="Ricardo Villalobos", year=2003, genres=["Electronic"]),
    make_record(4, title="1999", artist="Prince", year=1982, genres=["Funk / Soul", "Rock"]),
    make_record(5, title="Stone Killers", artist="Prince Charles And The City Beat Band", year=1982, genres=["Funk / Soul"]),
    make_record(6, title="Vocalcity", artist="Luomo", year=2000, genres=["Electronic"]),
]


def _filter(settings, store, criteria, **kw):
    store.save(make_snapshot(RECORDS))
    tool = next(t for t in make_browse_tools(settings, store) if t.name == "filter_records")
    return tool.fn(AgentSession(), FilterArgs(criteria=criteria, **kw))


def _titles(payload):
    return sorted(m["title"] for m in payload["matches"])


def test_several_values_of_a_single_valued_attribute_mean_any_of(settings, store):
    out = _filter(settings, store, [
        {"attribute": "year", "value": "2000"},
        {"attribute": "year", "value": "2003"},
    ])
    assert out["count"] == 3 and _titles(out) == ["Alcachofa", "Giros", "Vocalcity"]
    assert all(c["combined"] == "any-of" for c in out["criteria_applied"])
    assert "any-of" in out["criteria_notes"][0]


def test_any_of_still_ands_with_the_other_attributes(settings, store):
    out = _filter(settings, store, [
        {"attribute": "year", "value": "2000"},
        {"attribute": "year", "value": "2003"},
        {"attribute": "genre", "value": "Electronic"},
    ])
    assert _titles(out) == ["Alcachofa", "Vocalcity"]


def test_multi_valued_attributes_keep_and(settings, store):
    out = _filter(settings, store, [
        {"attribute": "genre", "value": "Rock"},
        {"attribute": "genre", "value": "Funk / Soul"},
    ])
    assert _titles(out) == ["1999"]
    assert "criteria_notes" not in out


def test_a_shortened_artist_name_finds_the_artist(settings, store):
    out = _filter(settings, store, [{"attribute": "artist", "value": "Charly"}])
    assert _titles(out) == ["Parte De La Religion"]
    assert out["criteria_applied"][0]["op"] == "contains"
    assert "named exactly 'Charly'" in out["criteria_notes"][0]


def test_an_exact_artist_name_never_widens(settings, store):
    # "Prince" exists exactly: "Prince Charles And…" must not ride along
    out = _filter(settings, store, [{"attribute": "artist", "value": "prince"}])
    assert _titles(out) == ["1999"]
    assert out["criteria_applied"][0]["op"] == "eq" and "criteria_notes" not in out


def test_a_name_nobody_has_is_still_absent(settings, store):
    out = _filter(settings, store, [{"attribute": "artist", "value": "Zzyzx"}])
    assert out["count"] == 0 and "do not invent" in out["note"]


def test_partial_names_do_not_apply_to_other_attributes(settings, store):
    out = _filter(settings, store, [{"attribute": "genre", "value": "Electro"}])
    assert out["count"] == 0


def test_a_round_single_year_says_what_the_decade_holds(settings, store):
    out = _filter(settings, store, [{"attribute": "year", "value": "2000"}])
    assert out["count"] == 2
    [note] = out["criteria_notes"]
    assert "decade='2000s'" in note and "(3 records)" in note
    # a year that is not round carries no hint
    assert "criteria_notes" not in _filter(settings, store, [{"attribute": "year", "value": "2003"}])


def test_the_decade_itself_counts_right_whatever_the_limit(settings, store):
    out = _filter(settings, store, [{"attribute": "decade", "value": "los 2000"}], limit=1)
    assert out["count"] == 3 and len(out["matches"]) == 1 and "criteria_notes" not in out


def test_the_prompt_says_a_named_decade_is_a_decade_and_how_to_count(settings):
    prompt = render_system_prompt(build_registry(settings))
    assert '"los 2000"' in prompt and "name a DECADE" in prompt
    assert "report its `count`" in prompt and "Never add up aggregation buckets" in prompt


def test_a_style_asked_as_a_genre_is_filtered_by_style(settings, tmp_path):
    """Owner replay 8 (2026-12-08): "¿cuántos discos de house tengo?" sent
    genre=House and answered zero — house is a Discogs style."""
    from collection_agent.agent import AgentSession
    from collection_agent.snapshot.store import SnapshotStore
    from collection_agent.tools.browse import FilterArgs, make_browse_tools
    from tests.conftest import make_record, make_snapshot

    store = SnapshotStore(tmp_path / "snapshot.json")
    store.save(make_snapshot([
        make_record(1, genres=["Electronic"], styles=["House", "Deep House"]),
        make_record(2, genres=["Electronic"], styles=["Techno"]),
        make_record(3, genres=["Rock"], styles=["Punk"]),
    ]))
    tool = next(t for t in make_browse_tools(settings, store) if t.name == "filter_records")

    def run(attribute, value):
        return tool.fn(AgentSession(), FilterArgs(criteria=[{"attribute": attribute, "value": value}]))

    house = run("genre", "House")
    assert house["count"] == 1
    assert house["criteria_applied"][0]["attribute"] == "style"
    assert "is a style" in house["criteria_notes"][0]
    # the reverse, and the untouched cases
    assert run("style", "Rock")["criteria_applied"][0]["attribute"] == "genre"
    assert run("genre", "Electronic")["count"] == 2
    assert "criteria_notes" not in run("genre", "Electronic")
    assert run("genre", "Polka")["count"] == 0  # in neither: an honest zero
