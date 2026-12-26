"""US2 browse tool: filter_records (contracts/agent-tools.md §1; FR-011/012/013).

Registry-driven: any registered attribute is filterable with its kind's ops;
criteria AND-combine. Unsupported attributes/ops are returned in
`unsupported_criteria` with the supported list — never silently dropped
(FR-013a). Empty results are explicit (FR-013b). Listings are capped
(settings FILTER_RESULT_LIMIT) with `truncated` disclosed, and the matched
instance ids are parked on the session for follow-ups ("their links",
"move those").
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from collection_agent.agent import AgentSession, ToolDef
from collection_agent.models import CollectionRecord, Snapshot
from collection_agent.registry import (
    AttributeRegistry,
    UnsupportedOp,
    build_registry,
    matches,
    matches_partial_name,
)
from collection_agent.settings import Settings
from collection_agent.snapshot.store import SnapshotStore
from collection_agent.tools.common import (
    load_for_serving,
    release_page_url,
    with_warnings,
)


class FilterCriterion(BaseModel):
    attribute: str = Field(description="Attribute name or alias (es/en), e.g. genre, década, label, country.")
    op: str = Field(
        default="eq",
        description="Operator — categorical: eq,in · numeric: eq,lt,lte,gt,gte,between,missing · "
        "text: contains,eq (text attributes like title default to contains when omitted)",
    )
    value: Any = Field(default=None, description="Comparison value ('between' takes [lo, hi]; 'missing' takes none).")


class FilterArgs(BaseModel):
    criteria: list[FilterCriterion] = Field(
        default_factory=list,
        description="Criteria to AND together, e.g. genre=House AND decade=1990s. "
        "Leave EMPTY to list the whole collection ('all my records', 'dame "
        "lista', 'cuántos tengo'): never invent a folder or a value for that.",
    )
    limit: int | None = Field(
        default=None, ge=1, le=200,
        description="Max records to list (default from settings). 'Show "
        "all/more records' means MORE ROWS: raise this (max 200) — it never "
        "changes the columns.",
    )
    include: list[str] = Field(
        default_factory=list,
        description="Extra per-record attributes — pass ONLY when the user "
        "NAMES them ('show their formats', 'con carpeta', 'and the labels'). "
        "'Show all/more records' is about row count, NOT attributes: use "
        "'limit' for that and leave this empty. Default columns: artist, "
        "title, year, country, Discogs link.",
    )


def _folder_names(snapshot: Snapshot) -> dict[int, str]:
    return {f.folder_id: f.name for f in snapshot.folders}


# 031 (agent-tools delta 20): what the model sends as a "folder" when the
# user asked for everything. Not folders — the criterion is dropped.
EVERYTHING_WORDS = frozenset({
    "all", "all folders", "all records", "any", "everything", "*",
    "todas", "todos", "todo", "toda", "todas las carpetas", "cualquiera",
    "general",
})
#: Discogs' catch-all folder: every record is "in" it, none is filed there
CATCH_ALL_FOLDER_ID = 0


def _resolve_folder(snapshot: Snapshot, value: Any) -> tuple[str, Any]:
    """What a folder criterion's value refers to: ("everything", None) |
    ("folder", "<id>") | ("unknown", value). A folder is named by its id
    or, as people do, by its name."""
    text = "" if value is None else str(value).strip()
    key = text.casefold()
    if not key or key in EVERYTHING_WORDS:
        return "everything", None
    for folder in snapshot.folders:
        if key in (str(folder.folder_id), folder.name.strip().casefold()):
            if folder.folder_id == CATCH_ALL_FOLDER_ID:
                return "everything", None
            return "folder", str(folder.folder_id)
    return "unknown", value


# attributes every listing entry already carries — never duplicated as extras
_DEFAULT_ATTRS = frozenset({"artist", "title", "year", "country"})


def _display(
    rec: CollectionRecord,
    folder_names: dict[int, str],
    settings: Settings,
    extras: list[Any] = (),
) -> dict[str, Any]:
    # replay finding 6 (020): the entry shape IS the rendered table — a lean
    # default beats prompt steering (013→014 precedent), and a capped title
    # keeps tables readable and answers cheap (matching is unaffected)
    title = rec.title
    cap = settings.listing_title_max_chars
    if len(title) > cap:
        title = title[: cap - 1].rstrip() + "…"
    entry: dict[str, Any] = {
        "instance_id": rec.instance_id,
        "artist": ", ".join(rec.artists) or "?",
        "title": title,
        "year": rec.year,
        "country": rec.country,
        "release_url": release_page_url(settings, rec),
    }
    for spec in extras:
        if spec.name == "folder":  # ids are internal; listings show names
            entry["folder"] = folder_names.get(rec.folder_id, str(rec.folder_id))
            continue
        value = spec.extract(rec)
        if isinstance(value, list):
            value = ", ".join(str(v) for v in value[:3])
        entry[spec.name] = value
    return entry


_ANY_OF_OPS = ("eq", "in")


def _build_tests(
    resolved: list[tuple[Any, str, Any]],
    applied: list[dict[str, Any]],
    records: list[CollectionRecord],
    notes: list[str],
    registry: AttributeRegistry | None = None,
) -> list[tuple[Any, Any]]:
    """One (spec, predicate) per criterion — or per GROUP of criteria.

    Two deterministic repairs of what the LLM commonly sends (owner replay
    2026-12-07; 013→014 precedent, enforcement over prompt steering):

    * several eq/in criteria on the same SINGLE-valued attribute
      (year=2000, year=2001, …) can never all hold, so they are read as
      any-of. Multi-valued attributes keep AND (genre=House AND
      genre=Techno is a real question).
    * an `eq` on a name attribute (artist, label) that no record carries
      exactly falls back to a partial match ("Charly" → "Charly Garcia").
      An exact match anywhere in the collection always wins.
    * an `eq` on genre (or style) whose value no record carries there but
      some record carries on the other one ("house" asked as a genre — it
      is a style) is evaluated on the other one (owner replay 8: "¿cuántos
      discos de house tengo?" answered zero).

    `applied` is updated in place to say what was really evaluated."""
    by_attr: dict[str, list[int]] = {}
    for index, (spec, op, _value) in enumerate(resolved):
        if not spec.multi and op in _ANY_OF_OPS:
            by_attr.setdefault(spec.name, []).append(index)
    grouped = {name: idx for name, idx in by_attr.items() if len(idx) > 1}

    tests: list[tuple[Any, Any]] = []
    done: set[int] = set()
    for index, (spec, op, value) in enumerate(resolved):
        if index in done:
            continue
        members = grouped.get(spec.name)
        if members:
            parts = [resolved[i] for i in members]
            done.update(members)
            for i in members:
                applied[i]["combined"] = "any-of"
            notes.append(
                f"{len(parts)} criteria on {spec.name!r} were read as any-of "
                "(one record cannot have several values of it)"
            )
            tests.append((
                spec,
                lambda rec, parts=parts: any(matches(s, rec, o, v) for s, o, v in parts),
            ))
            continue
        if (
            spec.partial_names
            and op == "eq"
            and value not in (None, "")
            and not any(matches(spec, rec, op, value) for rec in records)
        ):
            applied[index]["op"] = "contains"
            notes.append(
                f"no {spec.name} is named exactly {value!r}; matched every "
                f"{spec.name} whose name contains it — name the ones found"
            )
            tests.append((
                spec,
                lambda rec, spec=spec, value=value: matches_partial_name(spec, rec, value),
            ))
            continue
        other = registry.resolve(spec.sibling) if registry and spec.sibling else None
        if (
            other is not None
            and op == "eq"
            and value not in (None, "")
            and not any(matches(spec, rec, op, value) for rec in records)
            and any(matches(other, rec, op, value) for rec in records)
        ):
            applied[index]["attribute"] = other.name
            notes.append(
                f"{value!r} is not a {spec.name} in this collection but it is a "
                f"{other.name}: filtered by {other.name} instead — say so"
            )
            tests.append((
                other,
                lambda rec, other=other, op=op, value=value: matches(other, rec, op, value),
            ))
            continue
        tests.append((
            spec,
            lambda rec, spec=spec, op=op, value=value: matches(spec, rec, op, value),
        ))
    return tests


def _decade_hints(
    resolved: list[tuple[Any, str, Any]],
    records: list[CollectionRecord],
    registry: AttributeRegistry,
) -> list[str]:
    """A lone year=<round year> is how "los 2000" gets misread as the single
    year 2000. Say both counts at the decision point so the answer can be
    about what the user meant."""
    decade = registry.resolve("decade")
    years = [(s, v) for s, o, v in resolved if s.name == "year" and o == "eq"]
    if decade is None or len(years) != 1:
        return []
    try:
        year = int(float(years[0][1]))
    except (TypeError, ValueError):
        return []
    if year % 10:
        return []
    in_decade = sum(1 for rec in records if matches(decade, rec, "eq", f"{year}s"))
    return [
        f"year={year} is the single year {year}. If the user said 'los "
        f"{year}' / 'the {year}s' they mean the decade: filter decade="
        f"'{year}s' instead ({in_decade} records)"
    ]


def make_browse_tools(
    settings: Settings,
    store: SnapshotStore,
    registry: AttributeRegistry | None = None,
) -> list[ToolDef]:
    registry = registry or build_registry(settings)

    def filter_records(session: AgentSession, args: FilterArgs) -> dict[str, Any]:
        ctx = load_for_serving(store)
        if ctx.blocked:
            return ctx.blocked

        applied: list[dict[str, Any]] = []
        unsupported: list[dict[str, Any]] = []
        resolved: list[tuple[Any, str, Any]] = []
        notes: list[str] = []
        for crit in args.criteria:
            spec = registry.resolve(crit.attribute)
            if spec is None:
                unsupported.append(
                    {"attribute": crit.attribute, "reason": "unknown attribute",
                     "supported": registry.supported_names()}
                )
                continue
            # FR-010 (018): the LLM often omits op; for text attributes the
            # schema-wide eq default would recreate the false-absence failure.
            op = crit.op
            if spec.kind == "text" and "op" not in crit.model_fields_set:
                op = "contains"
            if op not in spec.ops:
                unsupported.append(
                    {"attribute": spec.name, "reason": f"op {op!r} not valid "
                     f"for {spec.kind}; valid ops: {list(spec.ops)}"}
                )
                continue
            value = crit.value
            if spec.name == "folder" and op in ("eq", "in"):
                # 031 (delta 20): "all" is not a folder, and a folder that
                # does not exist is not an empty collection
                asked = value if isinstance(value, list) else [value]
                outcomes = [_resolve_folder(ctx.snapshot, v) for v in asked]
                unknown = [v for kind, v in outcomes if kind == "unknown"]
                if any(kind == "everything" for kind, _ in outcomes):
                    notes.append(
                        f"folder {crit.value!r} was read as the whole "
                        "collection — no folder filter was applied"
                    )
                    continue
                if unknown:
                    return with_warnings(ctx, {
                        "criteria_applied": [],
                        "unsupported_criteria": [],
                        "matches": [],
                        "count": 0,
                        "truncated": False,
                        "unknown_folder": True,
                        "folders": [
                            f.name for f in ctx.snapshot.folders
                            if f.folder_id != CATCH_ALL_FOLDER_ID
                        ],
                        "note": f"there is no folder named {unknown[0]!r} — "
                        "this says NOTHING about how many records the "
                        "collection has. If the user asked for all their "
                        "records, call filter_records again with NO criteria. "
                        "Otherwise say the folder does not exist and name the "
                        "folders that do.",
                    })
                ids = [fid for _, fid in outcomes]
                value = ids if op == "in" else ids[0]
            resolved.append((spec, op, value))
            applied.append({"attribute": spec.name, "op": op, "value": crit.value})

        # listing extras: user-requested attributes, plus criterion attributes
        # whose op leaves per-record variety (eq/missing columns would repeat
        # one value down the table — noise, not information)
        extras: dict[str, Any] = {}
        for name in args.include:
            spec = registry.resolve(name)
            if spec is None:
                unsupported.append(
                    {"attribute": name, "reason": "unknown attribute (include)",
                     "supported": registry.supported_names()}
                )
            elif spec.name not in _DEFAULT_ATTRS:
                extras[spec.name] = spec
        for spec, op, _value in resolved:
            if op not in ("eq", "missing") and spec.name not in _DEFAULT_ATTRS:
                extras.setdefault(spec.name, spec)
        extra_specs = list(extras.values())

        if not resolved and unsupported:
            return with_warnings(ctx, {
                "criteria_applied": [],
                "unsupported_criteria": unsupported,
                "matches": [],
                "count": 0,
                "truncated": False,
                "note": "no evaluable criteria — tell the user which parts were "
                "not applicable and what attributes exist",
            })

        records = ctx.snapshot.records
        if not resolved:
            # 031 (delta 19): no criteria = the whole collection. It used
            # to answer zero, and "how many records do I have" came out 0.
            notes.append(
                "no criteria: this is the whole collection — count is its "
                "total number of records"
            )
        try:
            tests = _build_tests(resolved, applied, records, notes, registry)
            matched = [rec for rec in records if all(test(rec) for _, test in tests)]
        except UnsupportedOp as exc:
            return with_warnings(ctx, {
                "criteria_applied": applied,
                "unsupported_criteria": unsupported + [{"reason": str(exc)}],
                "matches": [], "count": 0, "truncated": False,
            })

        limit = args.limit or settings.filter_result_limit
        folder_names = _folder_names(ctx.snapshot)
        shown = matched[:limit]
        session.last_listing_instance_ids = [r.instance_id for r in shown]

        payload: dict[str, Any] = {
            "criteria_applied": applied,
            "unsupported_criteria": unsupported,
            "count": len(matched),
            "matches": [_display(r, folder_names, settings, extra_specs) for r in shown],
            "truncated": len(matched) > limit,
        }
        if len(matched) > limit:
            payload["truncation_note"] = f"showing {limit} of {len(matched)} matches"
        notes.extend(_decade_hints(resolved, records, registry))
        if notes:
            payload["criteria_notes"] = notes
        if not matched:
            # FR-009/FR-011 (018): at the zero-match decision point the LLM
            # follows this note over the standing prompt — with a text
            # criterion it must point toward the near-misses, not "not found".
            has_text = any(spec.kind == "text" for spec, _ in tests)
            non_text = [test for spec, test in tests if spec.kind != "text"]
            if has_text and non_text:
                fallback = [
                    rec for rec in records if all(test(rec) for test in non_text)
                ]
                shown_fb = fallback[:limit]
                payload["fallback_matches"] = [
                    _display(r, folder_names, settings, extra_specs) for r in shown_fb
                ]
                payload["fallback_count"] = len(fallback)
                session.last_listing_instance_ids = [r.instance_id for r in shown_fb]
                payload["note"] = (
                    "no records matched the text criterion — fallback_matches "
                    "lists the records matching the remaining criteria; inspect "
                    "them for a near-miss title (typo, extra suffix, accents) "
                    "and affirm it if it clearly is the requested record; only "
                    "report absence if none fits; do not invent results"
                )
            elif has_text:
                payload["note"] = (
                    "no records matched — before telling the user a record is "
                    "absent, loosen the search: drop the text criterion (e.g. "
                    "title) or retry with a shorter distinctive substring; "
                    "do not invent results"
                )
            else:
                payload["note"] = (
                    "no records matched — say so explicitly; do not invent results"
                )
        return with_warnings(ctx, payload)

    return [
        ToolDef(
            name="filter_records",
            description="List the records matching AND-combined attribute criteria "
            "(genre, decade, label, country, artist, format, rating, scarcity, …). "
            "With NO criteria it lists the whole collection and count is the "
            "total number of records. "
            "Entries carry artist/title/year/country/link by default; pass "
            "'include' for extra attributes the user asks to see (format, folder, "
            "…). Returns count, truncation, and names any criteria it could not "
            "apply. Sets the session's 'last listing' for follow-ups.",
            params_model=FilterArgs,
            fn=filter_records,
        )
    ]
