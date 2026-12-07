import { ApiError, isAbort } from '../../platform/api/client';
import { errorCode } from '../../platform/api/errors';
import type { Candidate, ScanResult } from '../../platform/api/types';
import { newId, type AppCtx, type ThreadEvent } from '../../platform/model';
import { scanApi } from './api';
import { candidateMeta, type MatchData, type SessionData, type SessionRow } from './model';
import { findMatch, openSession, scanSlice, unresolved } from './reducer';

export const OPEN_CAMERA = 'scan/openCamera';

let inFlight: AbortController | null = null;

const EXPIRED = ['superseded', 'unknown_candidate', 'unknown_master', 'unknown_scan'];

function resultEvent(token: string, result: ScanResult): ThreadEvent {
  return {
    type: 'scan/result',
    token,
    scanId: result.scan_id,
    source: result.source === 'photo' ? 'photo' : 'manual',
    candidates: result.candidates ?? [],
    evidence: result.evidence_summary.fields ?? {},
    evidenceKinds: result.evidence_summary.kinds ?? [],
    moreMatches: result.more_matches ?? false,
  };
}

async function identify(
  app: AppCtx,
  token: string,
  run: (signal: AbortSignal) => Promise<ScanResult>,
): Promise<void> {
  // a new scan supersedes the one in flight: abort it and never show it
  inFlight?.abort();
  const controller = new AbortController();
  inFlight = controller;
  try {
    const result = await run(controller.signal);
    app.dispatch(resultEvent(token, result));
  } catch (error) {
    if (isAbort(error) || controller.signal.aborted) return;
    if (error instanceof ApiError && error.code === 'superseded') return;
    app.dispatch({ type: 'scan/failed', token, code: errorCode(error) });
  } finally {
    if (inFlight === controller) inFlight = null;
  }
}

export function startScan(app: AppCtx, photo: File, retryOf?: boolean): Promise<void> {
  const token = newId('scan');
  app.dispatch({
    type: 'scan/photoChosen',
    token,
    photoId: newId('photo'),
    progressId: newId('progress'),
    previewUrl: URL.createObjectURL(photo),
    retryOf: Boolean(retryOf),
  });
  return identify(app, token, (signal) => scanApi.scan(photo, signal));
}

export function searchByName(text: string, app: AppCtx): Promise<void> {
  const token = newId('search');
  app.dispatch({ type: 'scan/searchStarted', token, progressId: newId('progress') });
  return identify(app, token, (signal) => scanApi.search(text, signal));
}

export async function addCandidate(app: AppCtx, scanId: string, candidate: Candidate): Promise<void> {
  const match = findMatch(app.getState(), scanId);
  if (!match || match.data.state === 'adding') return;
  const data: MatchData = match.data;
  // one tap adds another copy ONLY when the card already said it is owned
  const shownAsOwned =
    candidate.duplicate.state === 'in_collection' || data.state === 'needsDuplicateConfirm';
  app.dispatch({ type: 'scan/addStarted', scanId });
  try {
    const result = await scanApi.add(scanId, candidate.release_id, shownAsOwned);
    if (result.status === 'added') {
      const row: SessionRow = {
        kind: 'added',
        scanId,
        title: candidate.title,
        meta: candidateMeta(candidate),
        thumbUrl: candidate.thumb_url ?? null,
        extraCopy: shownAsOwned,
      };
      app.dispatch({ type: 'scan/added', scanId, row });
      app.refreshStatus();
    } else if (result.status === 'needs_duplicate_confirmation') {
      app.dispatch({ type: 'scan/needsDuplicate', scanId, duplicate: result.duplicate ?? null });
    } else {
      app.dispatch({ type: 'scan/addFailed', scanId, code: 'add_failed' });
    }
  } catch (error) {
    const code = errorCode(error);
    if (EXPIRED.includes(code)) app.dispatch({ type: 'scan/expired', scanId });
    else app.dispatch({ type: 'scan/addFailed', scanId, code });
  }
}

export function notThis(app: AppCtx, scanId: string): void {
  app.dispatch({ type: 'scan/notThis', scanId });
}

async function skipQuietly(scanId: string | null): Promise<void> {
  if (!scanId) return;
  try {
    await scanApi.skip(scanId);
  } catch {
    // already closed on the server, or unreachable: nothing was written either way
  }
}

export async function leaveForLater(app: AppCtx, scanId: string | null): Promise<void> {
  inFlight?.abort();
  await skipQuietly(scanId);
  app.dispatch({ type: 'scan/leftForLater', noteId: newId('note') });
}

export async function finishSession(app: AppCtx): Promise<void> {
  const state = app.getState();
  const session = openSession(state);
  if (!session) return;
  inFlight?.abort();
  const pending = unresolved(state);
  const pendingId = (pending?.data as { scanId?: string | null } | undefined)?.scanId ?? null;
  const scanIds = (session.data as SessionData).rows.flatMap((row) =>
    row.kind === 'added' ? [row.scanId] : [],
  );
  app.dispatch({ type: 'scan/sessionFinished', scanIds });
  await skipQuietly(pendingId);
}

export async function openEditions(app: AppCtx, scanId: string): Promise<void> {
  const match = findMatch(app.getState(), scanId);
  if (!match) return;
  const masterId = match.data.candidates[0]?.master_id ?? null;
  const fetched = match.data.fetched;
  if (fetched) {
    // already asked for this search: show what came back then
    app.dispatch({ type: 'scan/editionsOpen', scanId, fetch: false, ...fetched });
    return;
  }
  app.dispatch({ type: 'scan/editionsOpen', scanId, fetch: masterId !== null });
  if (masterId === null) {
    app.dispatch({ type: 'scan/editionsLoaded', scanId, versions: [], total: 0 });
    return;
  }
  try {
    const result = await scanApi.masterVersions(scanId, masterId);
    app.dispatch({
      type: 'scan/editionsLoaded',
      scanId,
      versions: result.candidates ?? [],
      total: result.total_versions ?? 0,
    });
  } catch (error) {
    const code = errorCode(error);
    if (EXPIRED.includes(code)) app.dispatch({ type: 'scan/expired', scanId });
    else app.dispatch({ type: 'scan/editionsFailed', scanId, code });
  }
}

export function closeEditions(app: AppCtx): void {
  if (scanSlice(app.getState()).editions) app.dispatch({ type: 'scan/editionsClose' });
}

/** After a reload: one finished card with what this server session added. */
export async function resumeScan(): Promise<ThreadEvent[]> {
  const log = await scanApi.session();
  const entries = [...(log.entries ?? [])].reverse(); // oldest first
  const rows: SessionRow[] = entries
    .filter((entry) => entry.outcome === 'added')
    .map((entry) => ({
      kind: 'added',
      scanId: entry.scan_id,
      title: entry.release_title ?? '',
      meta: '',
      thumbUrl: null,
      extraCopy: Boolean(entry.duplicate_add),
    }));
  const skipped = entries.filter((entry) => entry.outcome !== 'added').length;
  // the card sits where the session's last add happened
  const last = entries.filter((entry) => entry.outcome === 'added').at(-1);
  const at = last ? Date.parse(last.ts) : NaN;
  return rows.length > 0
    ? [{ type: 'scan/resumed', rows, skipped, ...(Number.isNaN(at) ? {} : { at }) }]
    : [];
}
