import { NetworkError } from '../../platform/api/client';
import { errorCode } from '../../platform/api/errors';
import { newId, type AppCtx, type ThreadEvent } from '../../platform/model';
import { chatApi } from './api';
import type { PlanData, UserData } from './model';
import { chatSlice } from './reducer';

async function deliver(app: AppCtx, id: string, text: string): Promise<void> {
  try {
    const reply = await chatApi.send(text);
    app.dispatch({
      type: 'chat/reply',
      id,
      reply: reply.reply,
      blocks: reply.blocks ?? [],
      plan: reply.pending_plan ?? null,
    });
    app.refreshStatus(); // the answer may have started a sync
  } catch (error) {
    if (error instanceof NetworkError) app.dispatch({ type: 'chat/unsent', id });
    else app.dispatch({ type: 'chat/failed', id, code: errorCode(error) });
  }
}

export function sendMessage(text: string, app: AppCtx): Promise<void> {
  const id = newId('msg');
  app.dispatch({ type: 'chat/send', id, text, progressId: newId('progress') });
  return deliver(app, id, text);
}

/** Re-send the SAME message once; it is never duplicated in the thread. */
export function retryMessage(app: AppCtx, id: string): Promise<void> {
  const found = app.getState().items.find((i) => i.id === id);
  const data = found?.data as UserData | undefined;
  if (!data || data.delivery !== 'failed') return Promise.resolve();
  app.dispatch({ type: 'chat/retry', id, progressId: newId('progress') });
  return deliver(app, id, data.text);
}

const GONE = ['no_pending_plan', 'plan_mismatch'];

export async function confirmPlan(app: AppCtx, itemId: string, data: PlanData): Promise<void> {
  if (data.state !== 'proposed') return;
  app.dispatch({ type: 'chat/planExecuting', itemId }); // not tappable from this moment
  try {
    const result = await chatApi.confirm(data.plan.plan_id);
    app.dispatch({
      type: 'chat/planResult',
      itemId,
      targetFolder: data.plan.target_folder_name,
      moves: result.moves ?? [],
    });
    app.refreshStatus();
  } catch (error) {
    const code = errorCode(error);
    app.dispatch(GONE.includes(code) ? { type: 'chat/planGone', itemId } : { type: 'chat/planError', itemId, code });
  }
}

export async function cancelPlan(app: AppCtx, itemId: string, data: PlanData): Promise<void> {
  if (data.state !== 'proposed') return;
  try {
    await chatApi.cancel(data.plan.plan_id);
    app.dispatch({ type: 'chat/planCancelled', itemId });
  } catch (error) {
    const code = errorCode(error);
    app.dispatch(GONE.includes(code) ? { type: 'chat/planCancelled', itemId } : { type: 'chat/planError', itemId, code });
  }
}

/** Named so the scan section can ask for it without importing this one. */
export const MOVE_SCANNED = 'chat/moveScanned';

export async function openPicker(app: AppCtx, scanIds: string[]): Promise<void> {
  app.dispatch({ type: 'chat/pickerOpen', scanIds });
  try {
    const result = await chatApi.folders();
    app.dispatch({
      type: 'chat/pickerFolders',
      folders: (result.folders ?? []).filter((folder) => !folder.is_scan_target),
    });
  } catch {
    // the list is a convenience: a new or typed folder still works
    app.dispatch({ type: 'chat/pickerFolders', folders: [] });
  }
}

export async function chooseFolder(app: AppCtx, name: string, create: boolean): Promise<void> {
  const picker = chatSlice(app.getState()).picker;
  if (!picker || picker.status === 'working') return;
  app.dispatch({ type: 'chat/pickerWorking' });
  try {
    const result = await chatApi.planFromScans(picker.scanIds, name, create);
    app.dispatch({ type: 'chat/planFromScans', plan: result.pending_plan });
  } catch (error) {
    app.dispatch({ type: 'chat/pickerError', code: errorCode(error) });
  }
}

export async function resumeChat(): Promise<ThreadEvent[]> {
  const history = await chatApi.history();
  const entries = history.entries ?? [];
  if (entries.length === 0 && !history.pending_plan) return [];
  return [{ type: 'chat/history', entries, pendingPlan: history.pending_plan ?? null }];
}
