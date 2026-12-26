# Amendment: scan API (031-first-tester-round)

One amendment for both addresses of the same functions: 022 `scan-api.md`
**delta 6** (after 024, 025, 026, 028 and 029's scope delta) and 030
`scan-api-v1.md` **delta 1**. Everything is additive: no field removed or
renamed, no status code changed, no existing error code changed.

## 1. Results follow `scan-matching.md`

`POST …/scan` and `GET …/search` return results judged, ordered and, where
needed, widened as `contracts/scan-matching.md` specifies. `candidates[0]`
remains the selected release (026) and is never a result that contradicts
what was read.

## 2. `Candidate` — two new fields

| Field | Type | Meaning |
|---|---|---|
| `agreement` | `"agrees"` \| `"unverified"` | `agrees`: a barcode, a title, an artist or a track read from the photo agrees with this release. `unverified`: nothing comparable was read; the person should check before adding. |
| `digital_only` | boolean | The release exists only as files. |

Both are present on every candidate, including those returned by
`…/master-versions` (`agreement: "unverified"` there, `digital_only`
computed).

## 3. `ScanResponse` — possibilities

| Field | Type | Meaning |
|---|---|---|
| `possibilities` | array of `Candidate` | Releases to choose from. Never a suggestion; a client MUST NOT pre-select one for a one-tap add. |
| `possibilities_kind` | `"looser_search"` \| `"label_only"` \| `null` | `looser_search`: the exact searches found nothing that agrees; these came from searching with fewer values. `label_only`: only a label was read. |

When `possibilities` is non-empty, `candidates` is empty and `message`
carries the existing no-results text, so a client that does not know the new
field behaves as for "no results".

Possibilities are registered in the session's allowlist with the scan. They
can be added through `…/add` under the existing gates (allowlisted release,
duplicate confirmation). The scan stays open while it has possibilities and
is auto-closed by the next scan like any open scan (022 FR-022).

## 4. Failed readings — codes and journal

| Code | Status | Meaning |
|---|---|---|
| `vision_unavailable` | 502 | (existing) The reading service refused, was busy, or the request failed. |
| `vision_timeout` | 502 | (new) No answer within `COLLECTION_AGENT_SCAN_VISION_TIMEOUT_S`. |
| `vision_unreadable` | 502 | (new) An answer arrived and was not usable after the retry. |

A failed reading that was not superseded is assigned a scan id and journaled
(see `amendment-022-scan-journal-2.md`). The error body is unchanged in shape
and still carries no secret: its message is the same redacted, cut reason the
journal records. A superseded reading still answers
`409 superseded` and journals nothing.

## 5. Ownership inside a session (022 FR-010, refined)

`duplicate.state` is `not_in_collection` from a `stale` snapshot when both
hold: the snapshot was `complete` immediately before this session's first
add, and no live write other than this session's adds has happened since
(the live-writes marker of 028 addendum 4 still equals the one recorded after
this session's latest add). In every other case a `stale` or `partial`
snapshot's absence remains `unknown`. Presence and this session's own adds
are reported as before.

## 6. Settings

| Variable | Default |
|---|---|
| `COLLECTION_AGENT_SCAN_SEARCH_BUDGET` | 8 |
| `COLLECTION_AGENT_SCAN_TRACKLIST_CHECKS_MAX` | 1 |

## 7. The tabbed page

Not edited. It shows suggestions ordered by the new rules, and "no results"
where the new app shows possibilities.
