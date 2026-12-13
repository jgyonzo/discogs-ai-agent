# Data Model: Sectioned API and conversation-first collection app (030)

Two sides: what the backend adds (small — almost everything reuses existing
models) and the app's own domain types. Nothing here changes a persisted
format except one optional snapshot field (§1.5).

## 1. Backend

### 1.1 Section and capability

| Name | Shape | Notes |
|---|---|---|
| `SectionId` | `"scan" \| "chat" \| "collection"` | Closed set in D2. `account`/`admin` arrive later. |
| `CapabilityProvider` | `() -> frozenset[SectionId]` | Injected into `mount_sectioned_api`. Default: all three. One provider feeds `/me` and route enforcement. |

### 1.2 Platform models (`api/platform/models.py`)

`MeResponse`
| Field | Type | Notes |
|---|---|---|
| `user.id` | str | `"local"` in local mode (029's implicit user id). |
| `user.display_name` | str | Discogs username in local mode. |
| `user.discogs_username` | str \| null | Connected Discogs account. |
| `sections` | list[`SectionId`] | Enabled sections, stable order. |
| `mode` | `"local"` | `"hosted"` arrives in D3. |
| `api` | dict[`SectionId`, int] | Current version per section (`{"scan":1,...}`). |

Fields D3/D5/D6 will add (`approval`, `discogs_connection`, `usage`) are
additive and absent in D2.

`PlatformStatusResponse`
| Field | Type | Notes |
|---|---|---|
| `collection.state` | `"current" \| "pending_changes" \| "incomplete" \| "changed_during_sync" \| "missing"` | Mapping in research R8. |
| `collection.record_count` | int \| null | Snapshot instances + `pending_adds` when known; null when `missing`. |
| `collection.synced_at` | str \| null | Snapshot `synced_at`, verbatim. |
| `collection.pending_adds` | int \| null | Adds of this session not yet in the snapshot; null = unknown. |
| `sync` | `SyncStatusView` | Existing model, verbatim. |

State mapping (normative):

| Snapshot | Last sync run state | `collection.state` |
|---|---|---|
| absent | any | `missing` |
| `partial` | any | `incomplete` |
| `stale` | `stale` | `changed_during_sync` |
| `stale` | other | `pending_changes` |
| `complete` | any | `current` |

### 1.3 Chat additions (`api/chat/models.py`)

`Block` (discriminated by `type`):

`RecordsBlock`
| Field | Type | Source |
|---|---|---|
| `type` | `"records"` | — |
| `count` | int | Tool payload `count`, verbatim. |
| `truncated` | bool | Tool payload, verbatim. |
| `rows[].instance_id` | int | Tool payload entry, verbatim. |
| `rows[].release_url` | str | Tool payload entry, verbatim. |
| `rows[].title` | str | Snapshot record with that `instance_id`. |
| `rows[].artists` | list[str] | Snapshot record. |
| `rows[].year` | int \| null | Snapshot record. |
| `rows[].folder_id` | int \| null | Snapshot record's `folder_id` (lets the client label folder 1). |
| `rows[].folder` | str \| null | Snapshot folder name for the record's `folder_id`. |
| `rows[].thumb_url` | str \| null | Snapshot record (§1.5). |

Rows whose `instance_id` is no longer in the snapshot are dropped and
`count` is left as the tool reported it (the block says "N de T").

`PlaylistBlock`
| Field | Type | Source |
|---|---|---|
| `type` | `"playlist"` | — |
| `links[].url` | str | `playlist_links` payload, verbatim. |
| `links[].label` | str | Payload, verbatim. |
| `record_count`, `video_count` | int | Payload, verbatim. |
| `skipped[]` | list of `{display, reason}` | Payload `skipped_records`, verbatim. |

`PendingPlanV1` = `PendingPlanView` fields (unchanged, incl. the legacy
display string `target_folder`) + `target_folder_name: str` (the bare name)
+ `creates_folder: bool`. Clients render from the two new fields, never from
the display string. Used wherever v1 returns a pending plan.

`MoveOutcomeView.error` is free diagnostic text (English, may quote
Discogs). Clients show their own wording: a known reason when the text
matches a documented case (instance no longer in the collection), a generic
"no se pudo mover" otherwise — never the raw string.

`MessageResponseV1` = `ChatResponse` fields (`reply`, `pending_plan` as
`PendingPlanV1`) + `blocks: list[Block]` (default `[]`).

`HistoryResponseV1` = `HistoryResponse` fields; each entry =
`ChatEntry` fields + `blocks: list[Block]` (default `[]`) +
`plan_result: {target_folder: str} | null`.

`PlanFromScansRequest`
| Field | Type | Rule |
|---|---|---|
| `scan_ids` | list[str], 1..200 | References only. Each must be an `added` outcome of this session's log; others go to `not_found`. |
| `target_folder_name` | str, non-empty | Matched case-folded against live folders. |
| `create_if_missing` | bool = false | As `propose_moves`. |

`PlanFromScansResponse` = `{pending_plan: PendingPlanV1, not_found: list[str]}`.

`ThreadExtras` (in-memory, per `WebChat`): `dict[int, EntryExtras]` keyed by
transcript index — `blocks`, `plan_result`. Process-lived like the
transcript; never persisted.

### 1.4 Collection additions (`api/collection/models.py`)

`FoldersResponse` = `{folders: [{folder_id: int, name: str, count: int,
is_scan_target: bool}]}` — live `get_folders` minus folder 0 ("All"), with
the configured scan folder flagged.

### 1.5 Snapshot (amendment)

`CollectionRecord.thumb_url: str | None = None` — instance pass, from
`basic_information.thumb` (empty string ⇒ `None`). Optional and defaulted:
snapshots written before 030 load unchanged; the field appears after the
next sync. No state-machine change, no new sync phase, no extra request.

### 1.6 Error envelope and new codes

Unchanged envelope `{"error": {"code", "message"}}`. New codes, sectioned
routes only:

| Status | Code | Where |
|---|---|---|
| 403 | `section_disabled` | any versioned route of a section not enabled |
| 409 | `unknown_scan` | `scan/v1/skip` with an id this session never issued |
| 404 | `folder_not_found` | `chat/v1/plan/from-scans` (payload adds `existing_folders`) |
| 400 | `invalid_target_folder` | same, folder 0 |
| 409 | `no_scans_resolved` | same, no id resolved to an add |
| 502 | `discogs_error` | `collection/v1/folders`, `plan/from-scans` live read failed |

### 1.7 Settings

`web_app_dir: Path` (`COLLECTION_AGENT_WEB_APP_DIR`, default
`<repo>/collection-web/dist`). Deployment configuration; not in
`PER_USER_FIELDS`.

## 2. App (`collection-web/`)

### 2.1 Thread

```ts
type ThreadItem =
  | { kind: 'greeting' }
  | { kind: 'user'; id; text; delivery: 'sent' | 'sending' | 'failed' }
  | { kind: 'agent'; id; text; blocks: Block[] }
  | { kind: 'photo'; id; previewUrl }            // object URL, never uploaded twice
  | { kind: 'progress'; id; what: 'reading' | 'searching' | 'thinking' | 'moving' }
  | { kind: 'match'; id; scanId; candidates; evidence; state: MatchState }
  | { kind: 'howToFind'; id; scanId | null; reason: 'notThis' | 'notRecognized' | 'nothingFound' }
  | { kind: 'session'; id; open: boolean; rows: SessionRow[]; skipped: number }
  | { kind: 'moveOffer'; id; scanIds: string[] }
  | { kind: 'plan'; id; plan: PendingPlan; state: 'proposed' | 'executing' }
  | { kind: 'planResult'; id; targetFolder; moves: MoveOutcome[] }
  | { kind: 'planCancelled'; id }
  | { kind: 'statusLine'; id; what: 'syncInterrupted' | 'syncFailed' | 'syncChanged' | 'added' }
  | { kind: 'error'; id; code: string; retry?: Action };

type ComposerMode = 'text' | 'search' | 'session';
type MatchState = 'open' | 'adding' | 'needsDuplicateConfirm' | 'expired';
type SessionRow =
  | { kind: 'added'; scanId; title; meta; thumbUrl; extraCopy: boolean }
  | { kind: 'unrecognized'; scanId | null };
```

Composer mode rules (from the prototype's state machine):

| Situation | Mode | Composer shows |
|---|---|---|
| No open session, no "¿Cómo lo buscamos?" card (a showing match included — amended 2026-12-07) | `text` | camera + "Preguntá o pedí algo…" |
| "¿Cómo lo buscamos?" open, no open session | `search` | camera + "O escribí artista y título…" |
| *(amended 2026-12-07: an open session no longer changes the composer; the `session` mode stays in the type, unused)* | | |

Transitions (normative; each is a reducer test):

| Event | Effect |
|---|---|
| photo chosen | append `photo` + `progress`; a previous unresolved `match` becomes skipped (in a session: `skipped += 1`) |
| scan result with candidates | replace `progress` with `match` |
| scan result without candidates | replace `progress` with `howToFind` (in a session too — amended 2026-12-07; the `unrecognized` row is gone) |
| add succeeded | match removed; row appended to the open `session` (opening one if none); mode stays `text` |
| add answered `needs_duplicate_confirmation` | match → `needsDuplicateConfirm` |
| add/skip answered `superseded` | match → `expired` |
| "Dejar para después" | server skip; in a session `skipped += 1`; otherwise a short agent line |
| chat message sent, or the card's "Moverlo/Moverlos a una carpeta" | session closed where it is; an unresolved match stays; the button opens the folder picker directly (no `moveOffer` item) — amended 2026-12-07 |
| message sent offline / failed | `user` item → `failed`, retry re-sends the same text |
| turn returned a plan | append `plan`; any earlier `plan` item becomes `planCancelled` |
| new message while a plan is proposed | plan item → `planCancelled` |
| reload | thread rebuilt from `chat/v1/history` + `scan/v1/session` (research R15) |

### 2.2 Section registry

```ts
interface SectionDefinition {
  id: SectionId;
  capability: SectionId;
  itemRenderers: Partial<Record<ThreadItem['kind'], ItemRenderer>>;
  composerActions?: ComposerAction[];     // e.g. scan: the camera button
  accountBlocks?: AccountBlock[];         // e.g. collection: status + sync
  reducer: (state, event) => state;       // the section's slice of transitions
  onResume?: (api) => Promise<ThreadEvent[]>;  // rebuild after reload
}
```

Registered iff `me.sections` includes `capability`. Unregistered ⇒ none of
its item kinds, actions or blocks exist.

### 2.3 Collection state wording (`features/collection`)

| `collection.state` / `sync.state` | Header text (catalog key) |
|---|---|
| `current` | "{n} discos · al día hace {t}" — green dot |
| `pending_changes`, `pending_adds = k` | "{n} discos · {k} sin sincronizar" — amber dot |
| `pending_changes`, `pending_adds = null` | "{n} discos · hay cambios sin sincronizar" |
| `incomplete` | "{n} discos · sincronización incompleta" + thread line with "Retomar" |
| `changed_during_sync` | "{n} discos · entró un cambio mientras sincronizaba" + "Sincronizar de nuevo" |
| `missing` | "Todavía no traje tu colección" + thread card "Sincronizar" |
| `sync.state = running` | "Sincronizando · {done} de {total}" (overrides the above) |
| `sync.state = failed` | previous state wording + thread line "La sincronización se cortó…" + "Retomar" |

### 2.4 Local storage

None for data. No collection data, transcript or photo is persisted on the
device (FR-043).
