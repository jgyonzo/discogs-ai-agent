# Amendment: 022 scan-journal schema — delta 2 (031-first-tester-round)

After 029's delta 1 (location per user). Additive: every existing line stays
valid and keeps its meaning; readers that ignore unknown fields are
unaffected. The eval's reading of `added` lines (023) is unchanged.

## 1. A failed reading is journaled

Outcome `failed` was written only for an add that Discogs rejected. It is now
also written when a photo could not be read:

| Field | Value |
|---|---|
| `outcome` | `failed` |
| `source` | `photo` |
| `scan_id` | issued for the attempt |
| `evidence_kinds` | `[]` |
| `detail` | `reading: <kind>: <reason>` — `<kind>` is `unavailable`, `timeout` or `unusable`; `<reason>` is the failure's message on one line, with anything shaped like a key or bearer credential replaced by `[redacted]`, cut to 200 characters |

No `release_id`, no `evidence`. The detail never contains a credential or any
part of the photo. A reading superseded by a newer scan is not journaled.

A failed add keeps its existing shape (`detail: "add failed: …"`), so the two
are told apart by the detail's prefix.

## 2. `search` — how the match was reached (optional field)

Present on lines written for a photo or a typed search from this feature on:

```json
"search": {
  "requests": 3,
  "rungs": [
    {"rung": "catno", "results": 18, "discarded": {"title": 18}},
    {"rung": "text", "results": 8, "kept": 4, "unconfirmed": {"title": 4}}
  ],
  "from": "candidates"
}
```

| Key | Meaning |
|---|---|
| `requests` | Discogs requests the scan made, track-list fetches included |
| `rungs[]` | In order: the rung's name and how many results it returned; `kept` — how many fit; `discarded` — catalog-search results dropped, by reason (`title`); `unconfirmed` — results of the words read that did not fit and were kept behind, by reason; `partial` — partial catalog hits kept behind |
| `from` | `candidates`, `possibilities` or `none` — where what was offered came from |

A typed search that had to be repeated with fewer words carries it too; its
looser rungs are named `fewer_words` and carry the text searched:

```json
{"rung": "fewer_words", "q": "Those Norwegians", "results": 40}
```

Absent on lines written before this feature, on a typed search that found
its results at once, on a failed reading, and on a photo with nothing read.

`evidence_kinds` keeps its meaning (the rungs tried) and now may also name
`catno_no_label`, `title_label`, `title` and `artist`.

## 3. Abandoned possibilities

A scan that ended in possibilities and was not acted on is closed by the next
scan as `skipped` ("auto-closed: superseded by a new scan"), with
`search.from: "possibilities"`. Before this feature the same situation was
journaled `no_match` at scan time.
