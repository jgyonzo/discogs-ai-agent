"""US1 analytics tools: aggregate_by, top_n, collection_value.

Deterministic aggregations over the snapshot (FR-004..FR-010). Counting unit
is the INSTANCE — every owned copy counts (FR-025) — so single-valued
distributions reconcile exactly with the collection size (SC-002).
Multi-valued attributes count per-record-per-value; the result says so
(FR-004). Missing values land in an explicit unknown bucket (FR-007).
Every ranking states its basis and how many records were excluded for
missing data (FR-006/008/010; system prompt relays it).
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

from collection_agent.agent import AgentSession, ToolDef
from collection_agent.models import CollectionRecord
from collection_agent.registry import AttributeRegistry, build_registry
from collection_agent.settings import Settings
from collection_agent.snapshot.store import SnapshotStore
from collection_agent.tools.common import (
    load_for_serving,
    release_page_url,
    with_warnings,
)


class AggregateArgs(BaseModel):
    attribute: str = Field(
        description="Attribute to aggregate by (canonical name or alias, es/en) — e.g. genre, label, country, decade."
    )


class TopNArgs(BaseModel):
    basis: Literal[
        "community_rating",
        "most_expensive",
        "rarest",
        "newest",
        "oldest",
        "recently_added",
    ] = Field(
        description="Ranking basis: community_rating (top rated), most_expensive "
        "(price of cheapest listed copy), rarest (scarcity signals), newest / "
        "oldest (by RELEASE YEAR — 'mi disco más nuevo / más viejo'), "
        "recently_added (by the date the owner ADDED it to the collection — "
        "'el último que agregué / compré', 'my latest addition')."
    )
    n: int = Field(default=10, ge=1, le=50, description="How many records to return.")


class _NoArgs(BaseModel):
    pass


def _added_at(rec: CollectionRecord) -> datetime | None:
    """When the owner added this copy; Discogs sends local-offset ISO
    timestamps, so they are compared as instants, never as strings."""
    if not rec.date_added:
        return None
    try:
        parsed = datetime.fromisoformat(rec.date_added)
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


_EPOCH = datetime.min.replace(tzinfo=timezone.utc)


def _display(rec: CollectionRecord, settings: Settings) -> dict[str, Any]:
    return {
        "instance_id": rec.instance_id,
        "artist": ", ".join(rec.artists) or "?",
        "title": rec.title,
        "year": rec.year,
        "release_url": release_page_url(settings, rec),
    }


def make_analytics_tools(
    settings: Settings,
    store: SnapshotStore,
    registry: AttributeRegistry | None = None,
) -> list[ToolDef]:
    registry = registry or build_registry(settings)

    # -- aggregate_by ----------------------------------------------------------

    def aggregate_by(_s: AgentSession, args: AggregateArgs) -> dict[str, Any]:
        ctx = load_for_serving(store)
        if ctx.blocked:
            return ctx.blocked
        spec = registry.resolve(args.attribute)
        if spec is None:
            return {
                "error": "unsupported_attribute",
                "attribute": args.attribute,
                "supported": registry.supported_names(),
            }

        records = ctx.snapshot.records
        total = len(records)
        counts: Counter[str] = Counter()
        unknown = 0
        for rec in records:
            value = spec.extract(rec)
            if value is None or value == []:
                unknown += 1
                continue
            values = value if isinstance(value, list) else [value]
            for v in values:
                counts[str(v)] += 1

        buckets = [
            {"value": v, "count": c, "pct": round(c / total * 100, 1)}
            for v, c in counts.most_common()
        ]
        note = (
            f"'{spec.name}' is multi-valued: records are counted once per value, "
            f"so bucket counts can sum to more than the {total} records; "
            "percentages are of records."
            if spec.multi
            else f"single-valued: bucket counts (plus the unknown bucket) sum to exactly {total} records."
        )
        return with_warnings(
            ctx,
            {
                "attribute": spec.name,
                "unit": "instances (every owned copy counts, duplicates included)",
                "total_records": total,
                "buckets": buckets,
                "unknown_bucket": {"label": spec.unknown_label, "count": unknown,
                                   "pct": round(unknown / total * 100, 1)},
                "counting_note": note,
            },
        )

    # -- top_n -------------------------------------------------------------------

    def top_n(session: AgentSession, args: TopNArgs) -> dict[str, Any]:
        ctx = load_for_serving(store)
        if ctx.blocked:
            return ctx.blocked
        records = ctx.snapshot.records
        extra_note: str | None = None

        if args.basis == "community_rating":
            eligible = [r for r in records if r.community_rating_avg is not None]
            eligible.sort(
                key=lambda r: (r.community_rating_avg, r.community_rating_count or 0),
                reverse=True,
            )
            items = [
                {
                    **_display(r, settings),
                    "community_rating_avg": r.community_rating_avg,
                    "votes": r.community_rating_count,
                }
                for r in eligible[: args.n]
            ]
            basis = (
                "Discogs community average rating (0–5); vote count shown — a "
                "high average on very few votes is weak evidence"
            )

        elif args.basis == "most_expensive":
            eligible = [r for r in records if r.lowest_price is not None]
            eligible.sort(key=lambda r: r.lowest_price, reverse=True)
            no_copies = sum(1 for r in records if r.num_for_sale == 0)
            items = [
                {
                    **_display(r, settings),
                    "lowest_price": r.lowest_price,
                    "num_for_sale": r.num_for_sale,
                }
                for r in eligible[: args.n]
            ]
            basis = (
                "price of the cheapest copy currently listed on Discogs (owner "
                "currency) — an availability signal, not an appraisal; records "
                f"with no copies for sale ({no_copies}) have no price signal"
            )

        elif args.basis in ("newest", "oldest"):
            newest = args.basis == "newest"
            eligible = [r for r in records if r.year]
            # same year ⇒ the copy added last goes first (a stable, stated order)
            eligible.sort(key=lambda r: _added_at(r) or _EPOCH, reverse=True)
            eligible.sort(key=lambda r: r.year, reverse=newest)
            shown = eligible[: args.n]
            items = [
                {**_display(r, settings), "date_added": r.date_added} for r in shown
            ]
            basis = (
                f"release year, {'newest' if newest else 'oldest'} first — the year "
                "of THIS edition as listed on Discogs (a reissue carries its own "
                "year), not the date it was added to the collection"
            )
            if shown:
                edge = shown[-1].year
                tied = sum(1 for r in eligible if r.year == edge) - sum(
                    1 for r in shown if r.year == edge
                )
                if tied:
                    extra_note = (
                        f"{tied} more record(s) are also from {edge} and are not "
                        "listed — say so; within one year the order is by date added"
                    )

        elif args.basis == "recently_added":
            dated = [(when, r) for r in records if (when := _added_at(r)) is not None]
            dated.sort(key=lambda pair: pair[0], reverse=True)
            eligible = [r for _, r in dated]
            items = [
                {**_display(r, settings), "date_added": r.date_added}
                for r in eligible[: args.n]
            ]
            basis = (
                "date the owner added each copy to the Discogs collection, most "
                "recent first (as of the last sync — a record added after it is "
                "not here yet)"
            )

        else:  # rarest
            scarcity = registry.resolve("scarcity")
            rank = {"very rare": 0, "rare": 1}
            eligible = []
            missing_data = 0
            common = 0
            for r in records:
                bucket = scarcity.extract(r)
                if bucket is None:
                    missing_data += 1
                elif bucket == "common":
                    common += 1
                if bucket in rank:
                    ratio = (
                        round(r.community_want / max(r.community_have, 1), 2)
                        if r.community_have is not None and r.community_want is not None
                        else None
                    )
                    eligible.append((rank[bucket], -(ratio or 0), r, bucket, ratio))
            eligible.sort(key=lambda t: (t[0], t[1]))
            items = [
                {
                    **_display(r, settings),
                    "scarcity": bucket,
                    "have": r.community_have,
                    "want": r.community_want,
                    "want_have_ratio": ratio,
                    "num_for_sale": r.num_for_sale,
                }
                for _, _, r, bucket, ratio in eligible[: args.n]
            ]
            basis = (
                f"scarcity signals: ≤{settings.rarity_max_for_sale} copies for sale, "
                f"or want/have ≥ {settings.rarity_want_have_ratio} (with have ≥ "
                f"{settings.rarity_min_have} to avoid small-sample noise); both → 'very rare'"
            )

        # a ranking is a listing too: "make a playlist with these" / "move
        # these" right after it must resolve to the ranked records
        if items:
            session.last_listing_instance_ids = [i["instance_id"] for i in items]

        if args.basis == "rarest":
            excluded = missing_data
            payload_extra = {
                "not_rare_count": common,
                "not_rare_note": f"{common} record(s) have market/community data "
                "but do not meet the rarity thresholds (they are 'common', not excluded)",
            }
        else:
            excluded = len(records) - len(eligible)
            payload_extra = {}
        return with_warnings(
            ctx,
            {
                "basis": basis,
                "requested_n": args.n,
                "items": items,
                "excluded_missing_data": excluded,
                "excluded_note": (
                    f"{excluded} record(s) lacked the data for this ranking and "
                    "were excluded — they are NOT necessarily low-ranked"
                    if excluded
                    else None
                ),
                **payload_extra,
                **({"ties_note": extra_note} if extra_note else {}),
            },
        )

    # -- collection_value ----------------------------------------------------------

    def collection_value(_s: AgentSession, _a: _NoArgs) -> dict[str, Any]:
        ctx = load_for_serving(store)
        if ctx.blocked:
            return ctx.blocked
        v = ctx.snapshot.meta.collection_value
        return with_warnings(
            ctx,
            {
                "basis": "Discogs' own collection-value estimate (as of last sync) — "
                "an estimate range, never an exact appraisal",
                "minimum": v.minimum,
                "median": v.median,
                "maximum": v.maximum,
                "as_of": ctx.snapshot.meta.synced_at,
            },
        )

    return [
        ToolDef(
            name="aggregate_by",
            description="Distribution of the collection by any supported attribute "
            "(genre, label, country, decade, format, …): counts + percentages with "
            "an explicit unknown bucket. Counting unit: instances.",
            params_model=AggregateArgs,
            fn=aggregate_by,
        ),
        ToolDef(
            name="top_n",
            description="Ranked records: top rated (community average + votes), "
            "most expensive (cheapest listed copy), rarest (scarcity signals), "
            "newest / oldest by release year, or recently_added (the latest "
            "additions to the collection). "
            "Always returns the ranking basis to state in the answer.",
            params_model=TopNArgs,
            fn=top_n,
        ),
        ToolDef(
            name="collection_value",
            description="Discogs' estimated value of the whole collection "
            "(minimum / median / maximum, with currency).",
            params_model=_NoArgs,
            fn=collection_value,
        ),
    ]
