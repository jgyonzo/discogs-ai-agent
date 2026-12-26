# Amendment: 017 discogs-consumption contract — delta 7 (031-first-tester-round)

After 022, 023, 024, 026, 029 and 030. **No new endpoint and no new write.**
Two existing reads are used in new ways.

## 1. `GET /database/search` — more calls per scan, new parameter combinations

| Call | Parameters | When |
|---|---|---|
| catalog without label | `catno` | the catalog + label search left nothing |
| title + label | `release_title`, `label` | looser search |
| title | `release_title` | looser search |
| artist | `artist` | looser search |
| label | `q` = the label's name | a reading with only a label (unchanged call, new presentation) |

`type=release` stays forced. Each call is one request for page 1. Looser
searches and the catalog searches use the catalog depth
(`COLLECTION_AGENT_SCAN_CATNO_SEARCH_DEPTH`) as `per_page`, so that results
can be ordered before the candidate cap is applied; the barcode,
artist + title and free-text searches keep the candidate cap, so their
requests are byte-identical to before.

Fields consumed are unchanged; `title`, `format` and `catno` are now also
read to judge agreement and to tell digital-only releases.

## 2. `GET /releases/{id}` — a new caller

The scan fetches a release to compare the title and tracks read from a photo
with its track list, only when nothing in a search fits yet and a result
whose title contradicts would otherwise be set aside, and at most
`COLLECTION_AGENT_SCAN_TRACKLIST_CHECKS_MAX` times per scan. Field consumed:
`tracklist[].title`. Nothing from this response is shown or stored.

## 3. Request volume

| Scan | Requests |
|---|---|
| First search leaves a result that is kept | 1 (unchanged) |
| Typical recovery (a rung discarded, the next one finds it) | 2–4 |
| Worst case | `COLLECTION_AGENT_SCAN_SEARCH_BUDGET` (default 8) |

Every request goes through the governed client and the shared rate budget
(029). A scan stops searching when its budget is reached and returns what it
has.
