# Contract: Scan matching (031)

A NEW contract. It governs how search results are judged against what was
read from a photo, how they are ordered, and what the scan returns when
nothing exact survives. It applies to every surface that uses the scan's
search: the new app, the tabbed page, and the eval. It extends 022's
precision ladder and preserves 024's exact-catalog ordering and 026's meaning
of `candidates[0]`.

## §1 Normalization

One function, used for every comparison in this contract:

1. Unicode compatibility decomposition; combining marks dropped (accents).
   Letters of every script are kept.
2. Case-folded.
3. Record sizes written as a format marker are removed: `12"`, `12”`,
   `7 inch`, `10″`. A bare number ("Vol. 12", "7 Seconds") is kept.
4. Discogs artist disambiguation removed: `(n)` and `*`.
5. Every run of characters other than letters and digits becomes one space.
6. Split into tokens; `ep` and `lp` are dropped unless nothing else would
   remain.

A search result's `title` is split on the first `" - "`: the left part is its
artist, the right part its title; with no separator the whole is the title
and the result has no artist to compare.

## §2 Comparing two values

| Condition, in this order | Result |
|---|---|
| Either value has no tokens | unclear |
| Both have numeric tokens and share none | contradicts |
| One token set contains the other | agrees |
| Similarity of the token strings ≥ 0.80 | agrees |
| Similarity < 0.50 and token overlap (intersection ÷ union) < 0.34 | contradicts |
| Otherwise | unclear |

Similarity is the standard library's sequence-matching ratio. The three
thresholds are constants of the matching module.

An artist that normalizes to `various`, `various artists` or `va`, on either
side, is never compared: the artist comparison is unclear.

Examples that the implementation MUST satisfy (each is a test row):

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
| "Smoke Vol. 2" | "Smoke Vol. 2 (2019 Remaster)" | agrees |
| "Marc Houle Breakout" | "Breakout 12”" | agrees |

## §3 Verdict for one search result

| Condition, in this order | Verdict | Points |
|---|---|---|
| The result came from the barcode search | agrees | 9 |
| The title contradicts, the artist does not agree, and the title read agrees with the result's artist | agrees | 3 if the artist read also agrees with the result's title, else 1 |
| The title contradicts and the artist does not agree | contradicts | — |
| Otherwise | agrees if points > 0, else unverified | title agrees 2 + artist agrees 1 |

**Only a title can make a result a different record.** The label is not part
of the verdict, and an artist alone never rules a result out: the reading
puts the label, or one track's artist, in that field often enough. An
agreeing artist keeps a result whose title differs — on a 12" the "title"
read is often a track.

**Names read the other way round.** A label prints two names and does not
say which is the artist. A title read that agrees (§2) with the result's
artist is that record read the other way round, not a different record: the
result agrees — on both names when the artist read agrees with the result's
title, otherwise on the artist alone. A result whose artist names nobody
("Various") is not compared this way. (Found by the eval replay of
2026-12-30: the reading "Clear" by "Cybotron" for Cybotron's "Clear".)

**Partial catalog hit.** On a catalog search, a result whose catalog number
is not an exact match (024's normalized equality) and whose points are 0 is
kept but marked partial: it is never the suggestion (§6).

**Track-list check.** When no result of a search agrees yet, a contradicted
result is looked up before being treated as another record: its release is
fetched and each of the title and the tracks read from the photo is compared
(§2) with each title in its track list. If any agrees, the verdict is agrees
with 2 points and basis `tracks`. It applies to exact catalog matches, and to
the first contradicted result of a search built from the words read. At most
`COLLECTION_AGENT_SCAN_TRACKLIST_CHECKS_MAX` releases are fetched per scan;
a verdict is shared by results with the same title or the same master, so
sibling pressings are not fetched again. A failed fetch is no rescue and
never a scan failure.

## §4 Order of the results that fit

Stable sort on, in order: points, descending; exact catalog match before
not; physical before digital-only (§5); the search's own order.

`candidates[0]` is the suggestion. It is never a contradicted result and
never a partial catalog hit.

## §5 Digital-only

A result is digital-only when its format list contains `File` and none of:
`Vinyl`, `CD`, `CDr`, `Cassette`, `Shellac`, `Lathe Cut`, `Acetate`,
`Flexi-disc`, `Box Set`, `DVD`, `SACD`, `Minidisc`, `Reel-To-Reel`. Any other
format name counts as physical. A master version's single comma-joined
format string is split on commas first.

## §6 The ladder

Searches run in this order; each is one request for one page:

| Rung | Kind | Sent to Discogs | Runs when |
|---|---|---|---|
| `barcode` | barcode | barcode | a barcode was read |
| `catno` | catalog | catalog number, with the label if one was read | a catalog number was read |
| `catno_no_label` | catalog | catalog number | a label was read and the previous rung left nothing |
| `artist_title` | words | artist + title | both were read |
| `text` | words | free text: artist, title (or the lead track), label — as since 022 | any of them was read |

An artist read as "Various Artists" is sent as "Various" and left out of the
free text.

What happens to a rung's results depends on its kind:

- **barcode** — all agree.
- **catalog** — the query did not contain the title, so results that
  contradict it are **dropped** (after the track-list check). Results that
  fit are ordered by §4; partial hits follow them in the search's order.
- **words** — the query was built from the words read, so nothing Discogs
  returned for them is dropped: results that fit are ordered by §4 and the
  contradicted ones follow in the search's order, marked `unverified`.

A rung **leaves a suggestion** when at least one of its results fits (is
neither contradicted nor a partial hit). The first rung that does ends the
ladder; its list, cut to the candidate cap, is `candidates`. A rung that does
not is remembered — its unconfirmed results (words) or partial hits (catalog)
— and the ladder continues.

Catalog rungs fetch the catalog depth (024); the other rungs fetch the
candidate cap, as before 031.

## §7 When no rung leaves a suggestion

In this order; the first that has something ends the scan, and what it has
is returned as `possibilities` with kind `looser_search`, never in
`candidates`:

1. **What the words read found** and could not be confirmed, in the
   search's own order.
2. **Looser searches** — the same values, fewer at a time; the first that
   returns anything stops:

   | Rung | Sent | Runs when |
   |---|---|---|
   | `title_label` | title + label | both were read |
   | `title` | title | a title was read |
   | `artist` | artist | an artist was read and is not "Various" |

   Its results are ordered by similarity to what was read (title weighted
   twice the artist). Looser searches fetch the catalog depth so the order
   is decided before the cap.
3. **Partial catalog hits** no search could back up, in the search's order.

Otherwise the scan found nothing.

## §7a A typed name

The search as typed is one request, unchanged since 022; its results are
`candidates`, in the search's own order (a typed name has no reading to
judge them against).

When it returns nothing and the name has more than one word, the name is
searched again with words left out, tightest first: one word less from the
end, one less from the start, two less from the end, and so on, never fewer
than two words (a two-word name is tried one word at a time). The first
search that returns anything stops; its results, ordered by closeness to
what was typed (share of the typed words found, then string similarity) and
cut to the candidate cap, are `possibilities` with kind `looser_search`.
These searches fetch the catalog depth and count against the same budget.

Checked against the live search on 2026-12-26 (read-only): "Those Norwegians
Da Kingdom D'mazda", "Thise Norwegians Da Kingue D'mazda" and "Pavel Iuding
Days Gone By" each return the right record first, in 4, 3 and 5 requests.

## §8 Label only

A reading that has a label and no barcode, catalog number, title, artist or
track makes one search by the label's name; its results are `possibilities`
with kind `label_only`.

## §9 Budget

One scan makes at most `COLLECTION_AGENT_SCAN_SEARCH_BUDGET` Discogs requests
(default 8), track-list fetches included. When the budget is reached the scan
returns what it has. A scan whose first search leaves a result that agrees
makes exactly one request.

## §10 Invariants (normative)

1. `candidates[0]` is never a contradicted result nor a partial catalog hit.
   A contradicted result is in `candidates` only behind a result that fits,
   and only when both came from the same search built from the words read.
2. `candidates` and `possibilities` are never both non-empty.
3. `possibilities` are registered for adding exactly like `candidates`; the
   server never adds one without the person's tap.
4. With a reading whose first search returns results that all agree, the
   answer is the pre-031 answer reordered by §4, from one request.
5. A barcode match is never dropped.
6. The number of Discogs requests per scan never exceeds the budget.
7. Every Discogs field shown to the person is still copied verbatim from the
   search result (019/022 discipline); matching reads fields, it does not
   rewrite them.
8. Nothing Discogs returned for the words read, and no partial catalog hit,
   is withheld from the person: it is in `candidates`, behind what fits, or
   in `possibilities`. Only results of a catalog search that contradict the
   title read are dropped.

## §11 The eval's seam

`find_candidates` returns the releases a person could pick: `candidates`
when there are any, otherwise `possibilities`. The eval therefore measures
whether the right record was offered. Its `rung` is the last search tried,
which for possibilities is a looser search.
