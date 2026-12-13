import { errorCode } from '../../platform/api/errors';
import type { AppCtx } from '../../platform/model';
import { collectionApi } from './api';

/** Returns an error code, or null when the sync started (or was running). */
export async function startSync(app: AppCtx): Promise<string | null> {
  try {
    await collectionApi.sync();
  } catch (error) {
    const code = errorCode(error);
    if (code !== 'sync_already_running') {
      app.dispatch({ type: 'collection/syncError', code });
      return code;
    }
  }
  app.refreshStatus(); // the header shows it at once
  return null;
}
