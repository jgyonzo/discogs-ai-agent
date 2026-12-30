# Pre-existing tests changed by 031

Every test that existed before this feature and was edited, with the reason.
No test was deleted, skipped or loosened beyond the expectation named here
(SC-009). Tests written by this feature and later updated by it (the
characterization files) are listed at the end.

## Changed expectations — behavior this feature corrects

| File · test | Before | After | Why |
|---|---|---|---|
| `tests/unit/test_scan_search.py` · `TestLadder::test_zero_result_rung_falls_through` | rungs `barcode, catno, artist_title` | `barcode, catno, catno_no_label, artist_title` | FR-021f: the catalog search is retried without the label |
| `tests/unit/test_scan_search.py` · `TestLadder::test_all_rungs_empty_returns_no_candidates` | rungs end at `text` | + `catno_no_label`, `title_label`, `title`, `artist` | FR-021a: looser searches before giving up |
| `tests/unit/test_scan_search.py` · `TestComposedFallback::test_all_rungs_including_text_empty` | rungs end at `text` | + `title`, `artist` | FR-021a |
| `tests/integration/test_scan_server.py` · `TestReplayRound1::test_no_match_journal_carries_evidence_values` | journaled rungs `barcode, text` | + `artist` | FR-021a; the journal lists the rungs tried |
| `tests/integration/test_scan_server.py` · `TestReplayRound1::test_cycle_1_label_only_now_queries_discogs` | the label's results are `candidates` | they are `possibilities`, kind `label_only`; `candidates` empty | FR-010: a label alone is never a suggestion |
| `tests/integration/test_scan_server.py` · `TestHonestFailures::test_vision_failure_maps_to_502` | `session.log == []` | one `failed` line, `detail` starting `reading: unavailable: ` | FR-024: a failed reading is journaled |
| `tests/integration/test_scan_server.py` · `TestManualSearchFlow::test_response_shape_parity_with_scan` | six response keys | + `possibilities`, `possibilities_kind` | additive response fields |

## Changed fixture values — the test's intent is unchanged

These tests check ladder order, isolation between users or the barcode gate.
Their fixtures paired a reading with a search result that named a different
record, which did not matter before and now means "not the match". The
result (or the reading) was changed to name the same record; what each test
asserts is the same. (025 T016 precedent.)

| File · test | Value changed |
|---|---|
| `tests/unit/test_scan_search.py` · `TestLadder::test_zero_result_rung_falls_through` | result title → "Alex Smoke - Simple Things" (the reading's) |
| `tests/unit/test_scan_search.py` · `TestLadder::test_implausible_barcode_never_reaches_the_wire` | result → title "Cybotron - Enter", catalog "D-216" (the reading's) |
| `tests/integration/test_eval_harness.py` · `TestReplayRun::test_gate_applies_through_rematerialization` | same result values as above |
| `tests/integration/test_tenancy_plugins.py` · the mocked `/database/search` answer | result title → "Some Artist - Some Title" (the reading's) |
| `tests/integration/test_two_user_failures.py`, `test_two_user_gates.py`, `test_two_user_isolation.py`, `test_two_user_occupancy.py` · `EVIDENCE` | reading → artist "Test Artist", title "Test Record" (the fixtures' default result) |
| `tests/integration/test_two_user_isolation.py` · `test_interleaved_scans_and_adds_stay_in_their_owners_files` | result titles "Alice Find" / "Bob Find" → "Test Artist - Test Record (Alice Find)" / "(Bob Find)" |

## Test helpers

| File | Change |
|---|---|
| `tests/fixtures/fake_client.py` | `get_release` returns `None` for a release the fixture does not hold (it raised `KeyError`): the scan now looks releases up, and an unknown id is a release Discogs does not have. New optional `search_handler` to tell searches apart by their parameters. |

## Regenerated

`collection-agent/contracts/collection-api-v1.openapi.json` — two fields on
`Candidate` (`agreement`, `digital_only`), two on `ScanResponse`
(`possibilities`, `possibilities_kind`), one on the session entry (`search`).

## App (`collection-web`)

| File | Change |
|---|---|
| `tests/msw/fixtures.ts` | `candidate()` and `scanResult()` carry the new response fields with their neutral values (`agreement: 'agrees'`, `digital_only: false`, `possibilities: []`, `possibilities_kind: null`); the generated types require them |
| `tests/features/howtofind.test.tsx` · "typing artist and title searches" | the search result is marked `unverified`, as the server now sends it, and two assertions were added: a typed search never shows the "check it" notice |
| `src/platform/api/schema.d.ts` | regenerated |
| `tests/reducer/scan.test.ts` · "No es este" turns the match into "¿Cómo lo buscamos?" | the item's data was exactly `{ scanId, reason }`; it now also carries `evidence` and `fromPhoto` (the card shows what was read and starts the name search from it) |
| `tests/guards/errors.test.ts` · `CONTRACT_CODES` | + `vision_timeout`, `vision_unreadable` (each has its own wording) |
| `tests/features/errors.test.tsx` · "a photo that could not be read offers retry and the name search" | not edited, and it passes — but what it sees changed: the failure is one card instead of an error line plus a card, and "Reintentar" sends the same photo instead of opening the camera. New tests next to it pin both. |

## Test helpers changed

| File | Change | Why |
|---|---|---|
| `collection-agent/tests/fixtures/sectioned.py` · `mask` | also masks `at` | A chat entry's wall-clock second. 030's `test_adding_scan_v2_changes_no_v1_answer` compares two cycles run one after the other and failed when a second ticked between them (seen 1 run in 4 on 2026-12-30). Not caused by this feature; no assertion is weakened beyond that field. |

## This feature's own characterization, updated by its fixes

| File | First pinned | Now |
|---|---|---|
| `tests/integration/test_tester_round_matching.py` | the tester's 15 readings: 3 right, 7 wrong, 5 nothing (commit `86fe9a7`) | 9 right, 5 right record first among the possibilities, 1 not offered, 0 wrong |
| `tests/unit/test_chat_listing_everything.py` | no criteria ⇒ count 0, "no criteria given"; folder "all"/"todas"/"*" ⇒ 0; empty stale copy ⇒ `empty_collection` (commit `86fe9a7`) | no criteria ⇒ the whole collection; those words ⇒ no folder filter; empty stale copy ⇒ `pending_only` |
