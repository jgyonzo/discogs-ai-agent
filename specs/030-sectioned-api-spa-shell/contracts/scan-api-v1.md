# Contract: Scan API v1 (030 — NEW; successor of 022 `scan-api.md` + amendments 1–4 for new clients)

Base path `/api/scan/v1`. Capability `scan`. Common rules:
`platform-api.md`.

**Normative statement.** Each route below is the 022/026/028 endpoint named
in its row — the same handler on the same per-user state — and its request,
success responses, refusals, status codes, journal effects and gates are
**those of that endpoint's contract, verbatim** (`specs/022-phone-record-scan/contracts/scan-api.md`
and its amendments through `amendment-022-scan-api-4.md`). This document
lists only what differs.

| Route | Is | Differences |
|---|---|---|
| `POST /scan` (multipart `photo`) | `POST /api/scan` | none |
| `GET /search?q=` | `GET /api/search` | none |
| `GET /master-versions?scan_id&master_id` | `GET /api/master-versions` | none |
| `POST /add` | `POST /api/add` | none |
| `POST /skip` | `POST /api/skip` | **gated** — §1 |
| `GET /session` | `GET /api/session` | none |

Legacy and v1 routes act on one state: a scan started through either
supersedes one in flight through the other; candidates registered through
either can be added through either.

## 1. Skip gate (the one behavioral difference)

`POST /skip` with a `scan_id` this session did not issue — not of the form
`<session_id>-<n>` with `1 ≤ n ≤` the number of ids issued — answers
`409 unknown_scan` and writes **no** journal line. For an issued id the
behavior is the legacy one (idempotent per scan id, journals `skipped`).
The legacy `POST /api/skip` is unchanged (it still accepts unknown ids —
029 recorded finding b).

## 2. Client obligations (not enforced by the server beyond the existing gates)

- **Duplicate confirmation.** `confirm_duplicate: true` may be sent on the
  first request only when the candidate was shown to the user with
  `duplicate.state == "in_collection"`. For any other state the client sends
  `false` and, on `needs_duplicate_confirmation`, shows the notice and
  requires another explicit action. The server-side gate is unchanged.
- **Outcome reading.** "Not recognized" = empty `candidates` and empty
  `evidence_summary.kinds`; "nothing found" = empty `candidates` with
  evidence. Clients do not parse `message`.
- **Links.** Release and master links come only from `release_page_url` /
  `master_page_url`.
- **"Why this edition".** Derived by the client from `evidence_summary.fields`
  against the candidate's `catno` / `labels`, with the normalization of
  `scan/search.py::normalize_catno`; shared test vectors live at
  `collection-agent/contracts/catno-normalization.vectors.json`.
- **Edition count.** `total_versions` is known only after
  `GET /master-versions`; v1 adds no request to learn it earlier.

## 3. Not in v1

Edition detail (images, barcode, runout of one release) — a documented
future addition to this section (additive: a new route).
