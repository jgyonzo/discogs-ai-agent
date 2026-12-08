import { describe, expect, it } from 'vitest';
import type { PlanData, UserData } from '../../src/features/chat/model';
import { chatSlice } from '../../src/features/chat/reducer';
import { kinds, run } from '../helpers';
import { plan } from '../msw/fixtures';

const send = (id: string, text = 'hola') => ({ type: 'chat/send', id, text, progressId: `p-${id}` });
const reply = (id: string, extra: object = {}) => ({ type: 'chat/reply', id, reply: 'respuesta', blocks: [], plan: null, ...extra });

describe('messages', () => {
  it('send → the message (sending) and "Pensando…"', () => {
    const state = run([send('m1')]);
    expect(kinds(state)).toEqual(['user', 'chatProgress']);
    expect(state.items[0].data).toEqual({ text: 'hola', delivery: 'sending' });
  });
  it('reply → sent, the answer with its blocks', () => {
    const blocks = [{ type: 'records', count: 1, truncated: false, rows: [] }];
    const state = run([send('m1'), reply('m1', { blocks })]);
    expect(kinds(state)).toEqual(['user', 'agent']);
    expect((state.items[0].data as UserData).delivery).toBe('sent');
    expect(state.items[1].data).toEqual({ text: 'respuesta', blocks });
  });
  it('not sent → the SAME message is marked, and retried without duplicating', () => {
    let state = run([send('m1'), { type: 'chat/unsent', id: 'm1' }]);
    expect(kinds(state)).toEqual(['user']);
    expect((state.items[0].data as UserData).delivery).toBe('failed');
    state = run([{ type: 'chat/retry', id: 'm1', progressId: 'p2' }], state);
    expect(kinds(state)).toEqual(['user', 'chatProgress']);
    state = run([reply('m1')], state);
    expect(kinds(state)).toEqual(['user', 'agent']);
  });
  it('a refused or failed turn shows an error and keeps the message', () => {
    const state = run([send('m1'), { type: 'chat/failed', id: 'm1', code: 'chat_busy' }]);
    expect(kinds(state)).toEqual(['user', 'chatError']);
    expect(state.items[1].data).toEqual({ code: 'chat_busy' });
  });
  it('history rebuilds the thread, with a pending plan', () => {
    const entries = [
      { kind: 'user', text: 'q', blocks: [] },
      { kind: 'assistant', text: 'a', blocks: [{ type: 'playlist', links: [] }] },
      { kind: 'error', text: 'english diagnostic', blocks: [] },
      { kind: 'plan_result', text: 'Moved 1/1', moves: [{ display: 'X', result: 'ok', error: null }],
        plan_result: { target_folder: 'Techno' }, blocks: [] },
      { kind: 'plan_cancelled', text: 'cancelled', blocks: [] },
    ];
    const state = run([{ type: 'chat/history', entries, pendingPlan: plan() }]);
    expect(kinds(state)).toEqual(['user', 'agent', 'chatError', 'planResult', 'planCancelled', 'plan']);
    expect(state.items[3].data).toMatchObject({ targetFolder: 'Techno' });
    expect(JSON.stringify(state.items)).not.toContain('english diagnostic');
  });
});

describe('plans', () => {
  const proposed = () => run([send('m1'), reply('m1', { plan: plan() })]);
  it('a turn that returns a plan appends it', () => {
    const state = proposed();
    expect(kinds(state)).toEqual(['user', 'agent', 'plan']);
    expect((state.items[2].data as PlanData).state).toBe('proposed');
  });
  it('a new message voids a waiting plan', () => {
    expect(kinds(run([send('m2')], proposed()))).toEqual(['user', 'agent', 'planCancelled', 'user', 'chatProgress']);
  });
  it('a newer plan voids the earlier one', () => {
    const state = run([send('m2'), reply('m2', { plan: plan({ plan_id: 'plan-2' }) })], proposed());
    expect(kinds(state).filter((k) => k === 'plan')).toHaveLength(1);
    expect((state.items.at(-1)?.data as PlanData).plan.plan_id).toBe('plan-2');
  });
  it('executing → result; cancel; gone; error keeps it tappable', () => {
    const state = proposed();
    const id = state.items[2].id;
    const executing = run([{ type: 'chat/planExecuting', itemId: id }], state);
    expect((executing.items[2].data as PlanData).state).toBe('executing');
    const done = run([{ type: 'chat/planResult', itemId: id, targetFolder: 'Techno',
      moves: [{ display: 'X', result: 'ok', error: null }] }], executing);
    expect(kinds(done)).toEqual(['user', 'agent', 'planResult']);
    expect(kinds(run([{ type: 'chat/planCancelled', itemId: id }], state)).at(-1)).toBe('planCancelled');
    expect(run([{ type: 'chat/planGone', itemId: id }], state).items.at(-1)).toMatchObject({
      kind: 'chatError', data: { code: 'no_pending_plan' },
    });
    const failed = run([{ type: 'chat/planError', itemId: id, code: 'network' }], executing);
    expect(failed.items[2].data).toMatchObject({ state: 'proposed', errorCode: 'network' });
  });
});

describe('moving what was scanned', () => {
  it('picker → plan card; a refusal stays in the picker', () => {
    let state = run([{ type: 'chat/pickerOpen', scanIds: ['s-1', 's-2'] }]);
    expect(chatSlice(state).picker).toMatchObject({ status: 'loading', scanIds: ['s-1', 's-2'] });
    state = run([{ type: 'chat/pickerFolders', folders: [{ folder_id: 3, name: 'Techno', count: 1, is_scan_target: false }] }], state);
    expect(chatSlice(state).picker?.status).toBe('ready');
    const refused = run([{ type: 'chat/pickerWorking' }, { type: 'chat/pickerError', code: 'folder_not_found' }], state);
    expect(chatSlice(refused).picker).toMatchObject({ status: 'ready', errorCode: 'folder_not_found' });
    expect(kinds(refused)).toEqual([]);
    state = run([{ type: 'chat/planFromScans', plan: plan() }], state);
    expect(kinds(state)).toEqual(['plan']);
    expect(chatSlice(state).picker).toBeNull();
  });
});
