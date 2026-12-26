# Data Model: First external tester round (031)

No new stored artifact. Additive fields on two response models and on the
scan-journal line, two new in-memory records, one new pure-function module.

## Matching (in memory, per scan)

### Normalized text

Produced by one function, used for every comparison: Unicode-decomposed with
accents removed, case-folded, punctuation turned into spaces, Discogs artist
disambiguation (`(5)`, `*`) removed, split into tokens; format words dropped
when comparing titles and artists.

### Comparison result

`agrees` | `contradicts` | `unclear` — for one value read against one value
of a search result. Rules in `contracts/scan-matching.md` §2.

### Verdict (per search result)

| Field | Values |
|---|---|
| `verdict` | `agrees` \| `unverified` \| `contradicts` (only a title contradicts) |
| `points` | title agrees 2, artist agrees 1; barcode search 9 |
| `basis` | which values decided it: `barcode`, `title`, `artist`, `tracks` |
| `partial_catno` | A catalog hit that is not exact and agrees on nothing: kept, never first |
| `digital_only` | format list has `File` and no physical carrier |

### Match result (what the ladder returns)

| Field | Notes |
|---|---|
| `candidates` | Suggestion-grade: not contradicted, ordered. `candidates[0]` is the suggestion (026). May be empty. |
| `possibilities` | From a looser search or a label-only reading. Empty when `candidates` is not. |
| `possibilities_kind` | `looser_search` \| `label_only` \| none |
| `more_matches` | As today, for the list returned |
| `rungs_tried` | As today, now including `catno_no_label`, `title_label`, `title`, `artist` |
| `trace` | For the journal: per rung, how many results, how many discarded and why, requests spent |

## Response models (additive)

### `Candidate`

| New field | Type | Default | Meaning |
|---|---|---|---|
| `agreement` | `agrees` \| `unverified` | `unverified` | Whether something read from the photo agrees with this release |
| `digital_only` | bool | `false` | A files-only release |

### `ScanResponse`

| New field | Type | Default | Meaning |
|---|---|---|---|
| `possibilities` | list of `Candidate` | `[]` | Releases to choose from; never a suggestion |
| `possibilities_kind` | `looser_search` \| `label_only` \| null | null | Why they are only possibilities |

`evidence_summary.fields` is unchanged and is what the app shows as "what was
read".

### Chat history entry (v1)

| New field | Type | On |
|---|---|---|
| `moved_instance_ids` | list of int | `plan_result` entries |

## Errors (additive codes)

| Code | HTTP | When | App says |
|---|---|---|---|
| `vision_unavailable` (existing) | 502 | The reading service refused, was busy, or the request failed | Try the same photo again |
| `vision_timeout` (new) | 502 | It did not answer within the cut-off | Try the same photo again |
| `vision_unreadable` (new) | 502 | It answered; the answer was not usable after the retry | Take a different photo |

## Scan-journal line (additive)

| Field | Change |
|---|---|
| `outcome: failed` | Now also written for a failed reading (was: failed add only), with `source: photo`, a scan id and `detail: "reading: <kind>: <reason>"` |
| `search` (new, optional) | The trace of the match: rungs, results, discarded counts by reason, requests spent, whether the outcome came from possibilities |

A scan that ends in possibilities stays open; if abandoned it is closed as
`skipped` by the next scan (022 FR-022), not as `no_match`.

## Scan session (in memory)

| New member | Meaning |
|---|---|
| `baseline_complete` | Whether the snapshot was `complete` immediately before this session's first add |
| `own_marker` | The live-writes marker after this session's most recent add |

Ownership check: a `stale` snapshot's "absent" is trusted iff
`baseline_complete` and the store's current marker equals `own_marker`.

## Chat tools

### `filter_records` arguments

| Field | Change |
|---|---|
| `criteria` | Optional; empty or absent ⇒ every record |

### `filter_records` result (additive notes)

| Situation | Result |
|---|---|
| No criteria | All records under `limit`; `count` is the total; note says the whole collection was listed |
| `folder` value meaning everything | Criterion dropped; note says so |
| `folder` value matching no folder | `unknown_folder: true`, `folders: [names]`, `count: 0`; the note says the folder does not exist |

### Blocked answers (`load_for_serving`)

| Snapshot | Block |
|---|---|
| None | `sync_required` (unchanged) |
| Zero records, `complete` | `empty_collection` (unchanged) |
| Zero records, `stale` | `pending_only` (new): records were added and are not synced yet |

### Collection facts (per v1 chat turn, transient)

| Fact | Source |
|---|---|
| Synced record count | `collection_state(...)` |
| Pending records: a number or unknown | same |
| State: current / pending changes / incomplete / changed during sync / missing | same |

## Settings (new)

| Variable | Default | Meaning |
|---|---|---|
| `COLLECTION_AGENT_SCAN_SEARCH_BUDGET` | 8 | Most Discogs requests one scan may make |
| `COLLECTION_AGENT_SCAN_TRACKLIST_CHECKS_MAX` | 1 | Most releases fetched to check a track list before discarding an exact catalog match |

## App state (collection-web, scan section)

| New / changed | Notes |
|---|---|
| Item kind `possibilities` | A list card: heading by kind, rows with add buttons, what was read |
| Match item | Carries `agreement`, `digital_only`, the values read |
| How-to-find item | Carries the values read, the failure kind when it came from a failed reading, and whether the hint was already shown this session |
| Session item | Adds know whether their instance was moved |
| Editions sheet | Two groups: versions of the suggestion's master; other results |

## App state, as built (slice 2)

No new item kind was needed; three existing shapes grew.

| Shape | Field | Meaning |
|---|---|---|
| match item | `possibilities: 'looser_search' \| 'label_only' \| null` | Set when the server sent a list instead of a suggestion. The item then renders as a list with one add button per entry; no entry is suggested, there is no "other editions" and no one-tap add. `candidates` holds the list. A suggestion always wins: the list is never shown next to one. |
| match item | `pendingReleaseId` | The entry being added, or the one the server asked an extra-copy confirmation for. A confirmation is sent only for that entry. |
| match item | `fromPhoto` | Whether there is a reading to show and to compare with. |
| how-to-find item | `evidence`, `fromPhoto` | What was read (or the name typed), shown open on the card; the name field starts from it. |
| how-to-find item | `failure` | The code of an attempt that failed. The same card then carries the wording for that code and the ways forward — a failure is one card, not an error line plus a card. |

**The attempt that can be repeated.** The last photo or typed name is held in
a module variable (memory only, never device storage) from the moment it is
sent until it is answered, left for later, replaced by a new attempt, or the
app starts again. "Reintentar" sends that same attempt. Failures another
photo would fix (`vision_unreadable`, `image_too_large`,
`unsupported_media_type`) do not offer it.

**Read values.** Artist, title, label, catalog number and barcode, each cut
at 60 characters; tracks, format hints and notes are not shown. Rendered as
text nodes.

**Rows of a list of possibilities.** Year · country; the first two distinct
label names · catalog number · the first two format descriptors. "Cannot
tell whether you own it" is said once for the list, not on every row.
