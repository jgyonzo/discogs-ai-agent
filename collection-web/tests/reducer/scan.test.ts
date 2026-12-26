// data-model §2.1 transitions that concern scanning.
import { describe, expect, it } from 'vitest';
import type { MatchData, SessionData } from '../../src/features/scan/model';
import { scanSlice } from '../../src/features/scan/reducer';
import type { ThreadState } from '../../src/platform/model';
import { kinds, run } from '../helpers';
import { candidate } from '../msw/fixtures';

const photoChosen = (token: string, retryOf = false) => ({
  type: 'scan/photoChosen', token, photoId: `p-${token}`, progressId: `g-${token}`, previewUrl: 'blob:x', retryOf,
});
const result = (token: string, scanId: string, n = 1, extra: object = {}) => ({
  type: 'scan/result', token, scanId, source: 'photo', evidence: {}, evidenceKinds: ['catno'],
  candidates: Array.from({ length: n }, (_, i) => candidate(100 + i)), moreMatches: false, ...extra,
});
const added = (scanId: string, extraCopy = false) => ({
  type: 'scan/added', scanId,
  row: { kind: 'added', scanId, title: `T ${scanId}`, meta: '', thumbUrl: null, extraCopy },
});
const match = (state: ThreadState) => state.items.find((i) => i.kind === 'match')?.data as MatchData;
const session = (state: ThreadState, index = 0) =>
  state.items.filter((i) => i.kind === 'session')[index]?.data as SessionData;

describe('one scan', () => {
  it('photo chosen → photo + progress', () => {
    expect(kinds(run([photoChosen('a')]))).toEqual(['photo', 'scanProgress']);
  });
  it('result with candidates → the progress becomes a match', () => {
    const state = run([photoChosen('a'), result('a', 's-1', 2)]);
    expect(kinds(state)).toEqual(['photo', 'match']);
    expect(match(state)).toMatchObject({ scanId: 's-1', state: 'open', othersKnown: null });
  });
  it('result without candidates → "¿Cómo lo buscamos?" with an honest reason', () => {
    const none = run([photoChosen('a'), result('a', 's-1', 0, { evidenceKinds: [] })]);
    expect(none.items.at(-1)).toMatchObject({ kind: 'howToFind', data: { reason: 'notRecognized', scanId: 's-1' } });
    const read = run([photoChosen('a'), result('a', 's-1', 0)]);
    expect(read.items.at(-1)).toMatchObject({ kind: 'howToFind', data: { reason: 'nothingFound' } });
  });
  it('a late result of a superseded scan is never rendered', () => {
    const state = run([photoChosen('a'), photoChosen('b'), result('a', 's-1')]);
    expect(kinds(state)).toEqual(['photo', 'scanProgress']);
    expect(scanSlice(state).token).toBe('b');
    expect(kinds(run([result('b', 's-2')], state))).toEqual(['photo', 'match']);
  });
  it('a failed identification replaces the progress with an error', () => {
    const state = run([photoChosen('a'), { type: 'scan/failed', token: 'a', code: 'vision_unavailable' }]);
    expect(state.items.at(-1)).toMatchObject({ kind: 'scanError', data: { code: 'vision_unavailable' } });
    expect(kinds(run([photoChosen('a'), { type: 'scan/failed', token: 'zzz', code: 'x' }]))).toContain('scanProgress');
  });
  it('add: adding → needs duplicate confirmation → added', () => {
    let state = run([photoChosen('a'), result('a', 's-1'), { type: 'scan/addStarted', scanId: 's-1' }]);
    expect(match(state).state).toBe('adding');
    state = run([{ type: 'scan/needsDuplicate', scanId: 's-1',
      duplicate: { state: 'in_collection', copies: 2, added_this_session: false, reason: null } }], state);
    expect(match(state)).toMatchObject({ state: 'needsDuplicateConfirm', duplicate: { copies: 2 } });
    state = run([added('s-1', true)], state);
    expect(kinds(state)).toEqual(['session']);
    expect(session(state)).toMatchObject({ open: true, skipped: 0, rows: [{ scanId: 's-1', extraCopy: true }] });
  });
  it('a failed add keeps the card usable; an expired one closes it', () => {
    const base = run([photoChosen('a'), result('a', 's-1'), { type: 'scan/addStarted', scanId: 's-1' }]);
    expect(match(run([{ type: 'scan/addFailed', scanId: 's-1', code: 'discogs_unavailable' }], base)))
      .toMatchObject({ state: 'open', errorCode: 'discogs_unavailable' });
    expect(match(run([{ type: 'scan/expired', scanId: 's-1' }], base)).state).toBe('expired');
  });
  it('"No es este" turns the match into "¿Cómo lo buscamos?"', () => {
    const state = run([photoChosen('a'), result('a', 's-1'), { type: 'scan/notThis', scanId: 's-1' }]);
    expect(kinds(state)).toEqual(['photo', 'howToFind']);
    // 031: the card also carries what was read, to show it and to start
    // the name search from it (was: exactly { scanId, reason })
    expect(state.items.at(-1)?.data).toEqual({ scanId: 's-1', reason: 'notThis', evidence: {}, fromPhoto: true });
  });
  it('possibilities → one card with a list, and no entry suggested', () => {
    const possible = [candidate(201), candidate(202)];
    const state = run([
      photoChosen('a'),
      result('a', 's-1', 0, { possibilities: possible, possibilitiesKind: 'label_only', evidence: { label: 'Perlon' } }),
    ]);
    expect(kinds(state)).toEqual(['photo', 'match']);
    expect(match(state)).toMatchObject({
      scanId: 's-1', possibilities: 'label_only', candidates: possible, state: 'open', pendingReleaseId: null,
    });
    // a suggestion wins: the list is never shown next to one
    const both = run([photoChosen('a'), result('a', 's-1', 1, { possibilities: possible, possibilitiesKind: 'looser_search' })]);
    expect(match(both)).toMatchObject({ possibilities: null });
    expect(match(both).candidates.map((c) => c.release_id)).toEqual([100]);
    // neither: "¿Cómo lo buscamos?", with what was read
    const neither = run([photoChosen('a'), result('a', 's-1', 0, { possibilities: [], evidence: { title: 'X' } })]);
    expect(neither.items.at(-1)).toMatchObject({
      kind: 'howToFind', data: { reason: 'nothingFound', evidence: { title: 'X' }, fromPhoto: true },
    });
  });
  it('the entry being added is remembered, so an extra copy is confirmed for that entry only', () => {
    const possible = [candidate(201), candidate(202)];
    let state = run([
      photoChosen('a'),
      result('a', 's-1', 0, { possibilities: possible, possibilitiesKind: 'looser_search' }),
      { type: 'scan/addStarted', scanId: 's-1', releaseId: 202 },
    ]);
    expect(match(state)).toMatchObject({ state: 'adding', pendingReleaseId: 202 });
    state = run([{ type: 'scan/needsDuplicate', scanId: 's-1',
      duplicate: { state: 'in_collection', copies: 1, added_this_session: false, reason: null } }], state);
    expect(match(state)).toMatchObject({ state: 'needsDuplicateConfirm', pendingReleaseId: 202 });
  });
  it('a name search replaces what was open and shows a match like any other', () => {
    let state = run([photoChosen('a'), result('a', 's-1'), { type: 'scan/notThis', scanId: 's-1' },
      { type: 'scan/searchStarted', token: 'q', progressId: 'g-q' }]);
    expect(kinds(state)).toEqual(['scanProgress']);
    state = run([result('q', 's-2', 1, { source: 'manual' })], state);
    expect(kinds(state)).toEqual(['match']);
    const empty = run([{ type: 'scan/searchStarted', token: 'q', progressId: 'g' },
      result('q', 's-3', 0, { source: 'manual' })]);
    expect(empty.items.at(-1)?.data).toMatchObject({ reason: 'searchEmpty' });
  });
  it('"Dejar para después" outside a session leaves a short line', () => {
    const state = run([photoChosen('a'), result('a', 's-1'), { type: 'scan/notThis', scanId: 's-1' },
      { type: 'scan/leftForLater', noteId: 'n' }]);
    expect(kinds(state)).toEqual(['scanNote']);
  });
});

describe('editions', () => {
  const open = () => run([photoChosen('a'), result('a', 's-1', 2), { type: 'scan/editionsOpen', scanId: 's-1', fetch: true }]);
  it('open → loaded sets the count of other editions', () => {
    const state = run([{ type: 'scan/editionsLoaded', scanId: 's-1', versions: [candidate(7), candidate(8)], total: 40 }], open());
    expect(scanSlice(state).editions).toMatchObject({ status: 'ready', total: 40, selected: null });
    expect(match(state).othersKnown).toBe(3);
  });
  it('select, close, failure, expiry', () => {
    let state = run([{ type: 'scan/editionsSelect', releaseId: 7 }], open());
    expect(scanSlice(state).editions?.selected).toBe(7);
    expect(scanSlice(run([{ type: 'scan/editionsClose' }], state)).editions).toBeNull();
    state = run([{ type: 'scan/editionsFailed', scanId: 's-1', code: 'discogs_unavailable' }], open());
    expect(scanSlice(state).editions).toMatchObject({ status: 'failed', errorCode: 'discogs_unavailable' });
    expect(match(state).state).toBe('open'); // the card stays usable
    state = run([{ type: 'scan/expired', scanId: 's-1' }], open());
    expect(scanSlice(state).editions).toBeNull();
    expect(match(state).state).toBe('expired');
  });
  it('adding from the sheet closes it', () => {
    expect(scanSlice(run([added('s-1')], open())).editions).toBeNull();
  });
});

describe('a session', () => {
  const first = () => run([photoChosen('a'), result('a', 's-1'), added('s-1')]);
  it('opens by itself on the first add and stacks the next ones in ONE card', () => {
    let state = first();
    for (let i = 2; i <= 30; i += 1) {
      state = run([photoChosen(`t${i}`), result(`t${i}`, `s-${i}`), added(`s-${i}`)], state);
    }
    expect(kinds(state)).toEqual(['session']);
    expect(session(state).rows).toHaveLength(30);
  });
  it('scanning the next one with a suggestion unresolved counts it as skipped', () => {
    const state = run([photoChosen('b'), result('b', 's-2'), photoChosen('c')], first());
    expect(session(state).skipped).toBe(1);
    expect(kinds(state)).toEqual(['session', 'photo', 'scanProgress']);
  });
  it('another photo of the SAME record is not a skip', () => {
    const state = run([photoChosen('b'), result('b', 's-2'), { type: 'scan/notThis', scanId: 's-2' },
      photoChosen('c', true)], first());
    expect(session(state).skipped).toBe(0);
  });
  it('a record not found asks how to search, in a session like anywhere', () => {
    const state = run([photoChosen('b'), result('b', 's-2', 0, { evidenceKinds: [] })], first());
    expect(kinds(state)).toEqual(['session', 'photo', 'howToFind']);
    expect(session(state)).toMatchObject({ skipped: 0, rows: [{ scanId: 's-1' }] });
    // moving on without resolving it is what counts it as left out
    expect(session(run([photoChosen('c')], state)).skipped).toBe(1);
  });
  it('"Dejar para después" in a session counts as skipped', () => {
    const state = run([photoChosen('b'), result('b', 's-2'), { type: 'scan/notThis', scanId: 's-2' },
      { type: 'scan/leftForLater', noteId: 'n' }], first());
    expect(session(state).skipped).toBe(1);
    expect(kinds(state)).toEqual(['session']);
  });
  it('asking to move closes the card and keeps a suggestion still showing', () => {
    const state = run([photoChosen('b'), result('b', 's-2'), { type: 'scan/sessionClosed' }], first());
    expect(session(state)).toMatchObject({ open: false, skipped: 0 });
    expect(kinds(state)).toEqual(['session', 'photo', 'match']);
  });
  it('a chat message closes the card where it is; the next scan goes below', () => {
    const state = run([{ type: 'chat/send', id: 'm', text: 'x', progressId: 'p' }, photoChosen('b')], first());
    expect(session(state).open).toBe(false);
    expect(kinds(state)[0]).toBe('session');
    expect(kinds(state).slice(-2)).toEqual(['photo', 'scanProgress']);
  });
  it('a later scan opens a NEW card', () => {
    const state = run([{ type: 'scan/sessionClosed' },
      photoChosen('b'), result('b', 's-2'), added('s-2')], first());
    expect(kinds(state).filter((k) => k === 'session')).toHaveLength(2);
    expect(session(state, 0).open).toBe(false);
    expect(session(state, 1)).toMatchObject({ open: true, rows: [{ scanId: 's-2' }] });
  });
  it('after a reload: one finished card with what was added', () => {
    const rows = [{ kind: 'added', scanId: 's-1', title: 'T', meta: '', thumbUrl: null, extraCopy: false }];
    const state = run([{ type: 'scan/resumed', rows }]);
    expect(session(state)).toEqual({ open: false, rows, skipped: 0 });
    expect(kinds(run([{ type: 'scan/resumed', rows: [] }]))).toEqual([]);
  });
});
