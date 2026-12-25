# Contract: Scan matching (031)

A NEW contract. It governs how search results are judged against what was
read from a photo, how they are ordered, and what the scan returns when
nothing exact survives. It applies to every surface that uses the scan's
search: the new app, the tabbed page, and the eval. It extends 022's
precision ladder and preserves 024's exact-catalog ordering and 026's meaning
of `candidates[0]`.

## §1 Normalization

One function, used for every comparison in this contract:

1. Unicode compatibility decomposition; combining marks and non-ASCII
   characters dropped.
2. Case-folded.
3. Discogs artist disambiguation removed: `(n)` and `*`.
4. Every run of characters other than letters and digits becomes one space.
5. Split into tokens.
6. For title and artist comparisons, format words are dropped: `ep`, `lp`,
   `12`, `7`, `10`, `inch`, `vinyl`, `single`, `album`.

A search result's `title` is split on the first `" - "`: the left part is its
artist, the right part its title; with no separator the whole is the title.

## §2 Comparing two values

| Condition, in this order | Result |
|---|---|
| The value read has no tokens | unclear |
| The result's value has no tokens (for example another script) | contradicts |
| Both have numeric tokens and the sets differ | contradicts |
| One token set contains the other | agrees |
| Similarity of the token strings ≥ 0.80 | agrees |
| Similarity < 0.50 and token overlap (intersection ÷ union) < 0.34 | contradicts |
| Otherwise | unclear |

Similarity is the standard library's sequence-matching ratio. The three
thresholds and the format-word list are constants of the matching module.

An artist that normalizes to `various`, `various artists` or `va`, on either
side, is never compared: the artist comparison is unclear.

Examples that the implementation MUST satisfy:

| Read | Result's value | Result |
|---|---|---|
| "BREAKOUT" | "Breakout 12”" | agrees |
| "Da Kingpe D'mazda" | "Da Kingue D'mazda" | agrees |
| "DETROIT ON THE MOVE VOL. 2" | "Detroit On The Move Vol. 2" | agrees |
| "DETROIT ON THE MOVE VOL. 2" | "Detroit On The Move Vol. 3" | contradicts |
| "DETROIT ON THE MOVE VOL. 2" | "Genie In The Jukebox" | contradicts |
| "DETROIT ON THE MOVE VOL. 2" | "Progressiv Attack" | contradicts |
| "Breakout" | "Was Ist Das" | contradicts |
| "Days Gone By" | a title in Cyrillic or Chinese characters | contradicts |
| "Pavel Iuding" (artist) | "Pavel Iudin" | agrees |
| "Various Artists" (artist) | "Jerry Hanlon" | unclear |

## §3 Verdict for one search result

| Condition, in this order | Verdict | Points |
|---|---|---|
| The result came from the barcode search | agrees | 9 |
| The title contradicts and the artist does not agree | contradicts | — |
| No title was read and the artist contradicts | contradicts | — |
| Otherwise | agrees if points > 0, else unverified | title agrees 2 + artist agrees 1 |

The label is not part of the verdict.

Two rules specific to the catalog search:

- **Partial hits.** A result whose catalog number is not an exact match
  (024's normalized equality) and whose points are 0 is discarded.
- **Track-list check.** Before an **exact** catalog match is discarded as
  contradicting, the release is fetched and each of the title and the tracks
  read from the photo is compared (§2) with each title in its track list. If
  any agrees, the verdict is agrees with 2 points and basis `tracks`. At most
  `COLLECTION_AGENT_SCAN_TRACKLIST_CHECKS_MAX` releases are fetched per scan;
  beyond that the result is discarded.

## §4 Order of the results that are kept

Stable sort on, in order: points, descending; exact catalog match before
not; physical before digital-only (§5); the search's own order.

`candidates[0]` is the suggestion. It is never a contradicted result.

## §5 Digital-only

A result is digital-only when its format list contains `File` and none of:
`Vinyl`, `CD`, `CDr`, `Cassette`, `Shellac`, `Lathe Cut`, `Acetate`,
`Flexi-disc`, `Box Set`, `DVD`, `SACD`, `Minidisc`, `Reel-To-Reel`. Any other
format name counts as physical.

## §6 The ladder

Searches run in this order; each is one request for one page:

| Rung | Sent to Discogs | Runs when |
|---|---|---|
| `barcode` | barcode | a barcode was read |
| `catno` | catalog number + label | both were read |
| `catno_no_label` | catalog number | a catalog number was read and the previous rung left nothing |
| `artist_title` | artist + title | both were read |
| `text` | free text of artist, title (or the lead track) | it would not repeat `artist_title`'s words |

An artist read as "Various Artists" is sent as "Various".

A rung **leaves nothing** when it returns no results or every result is
discarded under §3. The ladder then continues. The first rung that leaves
something ends the ladder: what it left, ordered by §4 and cut to the
candidate cap, is `candidates`.

## §7 Looser searches

When the ladder ends with nothing and a title or an artist was read:

| Rung | Sent | Runs when |
|---|---|---|
| `title_label` | title + label | both were read |
| `title` | title | a title was read |
| `artist` | artist | an artist was read and is not "Various" |

The first that returns anything ends the sequence. Its results are ordered by
similarity to what was read (title weighted twice the artist), cut to the
candidate cap, and returned as `possibilities` with kind `looser_search`.
They are never placed in `candidates`.

The name the person types follows the same rule: when the free-text search
returns nothing, it is retried with fewer of its words, and what is found is
returned as `possibilities`.

## §8 Label only

A reading that has a label and no barcode, catalog number, title, artist or
track goes straight to one search by the label's name; its results are
`possibilities` with kind `label_only`.

## §9 Budget

One scan makes at most `COLLECTION_AGENT_SCAN_SEARCH_BUDGET` Discogs
requests, track-list fetches included. When the budget is reached the scan
returns what it has. A scan whose first search leaves a result makes exactly
one request.

## §10 Invariants (normative)

1. No contradicted result is ever in `candidates`.
2. `candidates` and `possibilities` are never both non-empty.
3. `possibilities` are registered for adding exactly like `candidates`; the
   server never adds one without the person's tap.
4. With a reading for which the first search leaves results that all agree,
   the result is the pre-031 result reordered by §4 — and identical to it
   when no result is digital-only and none has more points than another.
5. A barcode match is never discarded.
6. The number of Discogs requests per scan never exceeds the budget.
7. Every Discogs field shown to the person is still copied verbatim from the
   search result (019/022 discipline); matching reads fields, it does not
   rewrite them.
