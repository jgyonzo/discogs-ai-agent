import { describe, expect, it } from 'vitest';
import { headerText, lineFor } from '../../src/features/collection/headerText';
import { status } from '../msw/fixtures';

const NOW = Date.parse('2026-12-05T20:00:00Z');
const SYNCED = '2026-12-05T18:00:00Z';

describe('the collection state in the person’s words', () => {
  it('current', () => {
    expect(headerText(status({ synced_at: SYNCED }), NOW)).toEqual({
      text: '402 discos · al día hace 2 h', dot: 'ok',
    });
  });
  it('pending additions, counted', () => {
    expect(headerText(status({ state: 'pending_changes', record_count: 404, pending_adds: 2 }), NOW))
      .toEqual({ text: '404 discos · 2 sin sincronizar', dot: 'warn' });
    expect(headerText(status({ state: 'pending_changes', record_count: 403, pending_adds: 1 }), NOW).text)
      .toBe('403 discos · 1 sin sincronizar');
  });
  it('pending changes that cannot be counted are not guessed', () => {
    expect(headerText(status({ state: 'pending_changes', pending_adds: null }), NOW).text)
      .toBe('402 discos · hay cambios sin sincronizar');
  });
  it('incomplete, changed during sync, missing', () => {
    expect(headerText(status({ state: 'incomplete' }), NOW).text).toBe('402 discos · sincronización incompleta');
    expect(headerText(status({ state: 'changed_during_sync' }), NOW).text)
      .toBe('402 discos · entró un cambio mientras sincronizaba');
    expect(headerText(status({ state: 'missing', record_count: null }), NOW))
      .toEqual({ text: 'Todavía no traje tu colección', dot: 'none' });
  });
  it('a running sync overrides everything', () => {
    expect(headerText(status({ state: 'pending_changes' }, { state: 'running', done: 120, total: 403 }), NOW))
      .toEqual({ text: 'Sincronizando · 120 de 403', dot: 'busy' });
    expect(headerText(status({}, { state: 'running' }), NOW).text).toBe('Sincronizando…');
    // the first phase counts pages, not records: never shown as "1 de 5"
    expect(headerText(status({}, { state: 'running', phase: 'instances', done: 1, total: 5 }), NOW).text)
      .toBe('Sincronizando · buscando tus discos en Discogs…');
    expect(headerText(status({}, { state: 'running', phase: 'enrichment', done: 7, total: 403 }), NOW).text)
      .toBe('Sincronizando · 7 de 403');
  });
  it('one record is singular; times read naturally', () => {
    expect(headerText(status({ record_count: 1, synced_at: SYNCED }), NOW).text).toBe('1 disco · al día hace 2 h');
    expect(headerText(status({ synced_at: '2026-12-05T19:59:30Z' }), NOW).text).toContain('hace un momento');
    expect(headerText(status({ synced_at: '2026-12-05T19:20:00Z' }), NOW).text).toContain('hace 40 min');
    expect(headerText(status({ synced_at: '2026-12-02T19:20:00Z' }), NOW).text).toContain('hace 3 días');
  });
  it('never shows an internal term', () => {
    const states = ['current', 'pending_changes', 'incomplete', 'changed_during_sync', 'missing'] as const;
    for (const state of states) {
      expect(headerText(status({ state }), NOW).text).not.toMatch(/snapshot|stale|partial|_/i);
    }
  });
});

describe('the line the thread carries', () => {
  it('maps each situation', () => {
    expect(lineFor(status())).toBeNull();
    expect(lineFor(status({ state: 'pending_changes' }))).toBeNull();
    expect(lineFor(status({ state: 'missing' }))).toBe('missing');
    expect(lineFor(status({ state: 'incomplete' }))).toBe('syncInterrupted');
    expect(lineFor(status({}, { state: 'failed' }))).toBe('syncInterrupted');
    expect(lineFor(status({ state: 'changed_during_sync' }, { state: 'stale' }))).toBe('syncChanged');
    expect(lineFor(status({ state: 'incomplete' }, { state: 'running' }))).toBeNull();
  });
});
