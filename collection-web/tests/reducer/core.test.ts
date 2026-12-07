import { describe, expect, it } from 'vitest';
import { orderByTime } from '../../src/platform/model';
import { registerSections } from '../../src/platform/registry';
import { composerMode } from '../../src/thread/reducer';
import { ALL, EMPTY, kinds, run } from '../helpers';
import { candidate } from '../msw/fixtures';

const photoChosen = (token: string) => ({
  type: 'scan/photoChosen', token, photoId: `p-${token}`, progressId: `g-${token}`, previewUrl: 'blob:x',
});
const result = (token: string, scanId: string, n = 1) => ({
  type: 'scan/result', token, scanId, source: 'photo', evidence: {}, evidenceKinds: ['catno'],
  candidates: Array.from({ length: n }, (_, i) => candidate(100 + i)), moreMatches: false,
});
const added = (scanId: string) => ({
  type: 'scan/added', scanId,
  row: { kind: 'added', scanId, title: 'T', meta: '', thumbUrl: null, extraCopy: false },
});

describe('composer mode rules', () => {
  it('text when nothing is open', () => {
    expect(composerMode(EMPTY, ALL)).toBe('text');
  });
  it('search while a suggestion is unresolved and no session is open', () => {
    const state = run([photoChosen('a'), result('a', 's-1')]);
    expect(composerMode(state, ALL)).toBe('search');
    const how = run([{ type: 'scan/notThis', scanId: 's-1' }], state);
    expect(kinds(how)).toContain('howToFind');
    expect(composerMode(how, ALL)).toBe('search');
  });
  it('session while a session is open — even with a suggestion unresolved', () => {
    const state = run([photoChosen('a'), result('a', 's-1'), added('s-1')]);
    expect(composerMode(state, ALL)).toBe('session');
    const next = run([photoChosen('b'), result('b', 's-2')], state);
    expect(composerMode(next, ALL)).toBe('session');
  });
  it('back to text when the session is finished', () => {
    const state = run([photoChosen('a'), result('a', 's-1'), added('s-1'),
      { type: 'scan/sessionFinished', scanIds: ['s-1'] }]);
    expect(composerMode(state, ALL)).toBe('text');
  });
  it('without the scan section there is only text', () => {
    const sections = registerSections(['chat', 'collection'], ALL);
    expect(sections.map((s) => s.id)).toEqual(['chat', 'collection']);
    const state = run([photoChosen('a'), result('a', 's-1')]);
    expect(composerMode(state, sections)).toBe('text');
  });
});

describe('order of a rebuilt thread', () => {
  const it0 = (id: string, at?: number) => ({ id, kind: 'k', section: 'platform' as const, data: {}, ...(at == null ? {} : { at }) });
  it('sorts by time; an item without one stays after the one before it', () => {
    const sorted = orderByTime([it0('c', 30), it0('c-note'), it0('a', 10), it0('b', 20), it0('b-note')]);
    expect(sorted.map((i) => i.id)).toEqual(['a', 'b', 'b-note', 'c', 'c-note']);
  });
  it('changes nothing when no item has a time', () => {
    expect(orderByTime([it0('x'), it0('y')]).map((i) => i.id)).toEqual(['x', 'y']);
  });
});

describe('section registry', () => {
  it('registers only enabled sections, in a stable order', () => {
    expect(registerSections(['collection', 'scan'], ALL).map((s) => s.id)).toEqual(['scan', 'collection']);
    expect(registerSections([], ALL)).toEqual([]);
  });
});
