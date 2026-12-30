# Quickstart: First external tester round (031)

## Run the suites

```bash
cd collection-agent && pip install -e ".[dev]" && pytest      # no live calls
cd collection-web && npm ci && npm run check && npm run build
```

After changing a response model, regenerate the published description and the
app's types (the backend test and `npm run check:schema` say when they are
stale):

```bash
cd collection-agent && python -m collection_agent.api.openapi > contracts/collection-api-v1.openapi.json
cd collection-web && npm run gen:api
```

## Use it

```bash
cd collection-agent && python -m collection_agent serve
# phone: http://<laptop LAN IP>:8022/app/
```

What is different for the person:

- "¿Cuántos discos tengo?", "Dame lista", "Mostrame todos mis discos" answer
  with the real collection.
- With records scanned and not synced, the chat says so instead of "0".
- A match card shows what was read from the photo.
- When the exact record is not found, a short list of possibilities appears
  instead of nothing — or instead of a wrong record.
- A failed reading shows one card: retry the same photo, or take another.
- The greeting says what to photograph.

## Live checks (need a Discogs token and an OpenAI key; not part of the suites)

Run from a development session with credentials. Record the date and the
numbers here.

- [ ] **SC-002a — the three questions.** On a collection with records, ten
      fresh conversations each, default model: "¿Cuántos discos tengo?",
      "Dame lista", "Mostrame todos mis discos". Expected 10 of 10 each.
      *Before (2026-12-25): 2 of 4, 0 of 4, 0 of 4.*
- [ ] **SC-001 / SC-002 — the tester's sequence.** Empty collection → add by
      scanning → ask the count (mentions the pending records, never "vacía")
      → sync → ask again in the same conversation (the synced count). Ten
      runs.
- [ ] **SC-004a — the five frames.** Three runs each through the real reading
      and the live search. Expected: no wrong record as the suggestion; the
      right record suggested or listed in at least 12 of 15.
      *Before (2026-12-25): 6 wrong, 3 right, of 15. Prototype of the rules,
      same readings: 0 wrong, 14 right or listed.*
- [ ] **Requests per scan.** For each of the 15 runs, the number of Discogs
      requests is within the budget; a clean catalog match makes one.

## Owner validation checklist

On the owner's machine, with the real collection.

- [x] **SC-005 — no regression on the eval.** Replay the most recent eval run
      before and after this feature (`python -m collection_agent eval-run
      --replay <run_id>`), compare `results.jsonl`: zero hit→miss changes; the
      number of misses whose first candidate was a wrong record does not
      rise. Record both run ids.
      *Run 2026-12-30 from a cloud session on the owner's eval data (not on
      the owner's machine), source run `20260711-222805Z-discogs`: before
      `20261230-230950Z-replay`, after `20261230-231655Z-replay`. 0 hit→miss,
      3 miss→hit; misses with a wrong record suggested first 23 → 13; a
      different record suggested first, over all readings, 22 → 10. One
      regression found and fixed on the way. Details: research.md R6c.*
- [ ] **One record that used to work** (catalog number on the label): one
      photo, one tap, added — as before.
- [ ] **One white label or a record with only track names on the label**:
      the suggestion is the right record (the track-list check).
- [ ] **A handwritten note** with artist and title: the card shows what was
      read; the record is suggested or listed.
- [ ] **A 12" that also has a digital release**: the suggestion is the vinyl.
- [ ] **Chat**: the three questions above, once each, with the owner's model
      and once with the default model.
- [ ] **A scanning session after a completed sync**: the second and later
      cards say whether the record is already owned, not "no pude comprobar".
- [ ] **Move a scanned record**, reload: its card no longer offers the move.
- [ ] **SC-008** — hand the app to one new person without explaining it; note
      what they photograph for their second record.
- [ ] No internal term or code seen in any new text.
