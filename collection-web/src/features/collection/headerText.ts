// The collection's state in the person's words (pure; exhaustively tested).
import type { PlatformStatus } from '../../platform/api/types';
import { ago, discos, plural, t } from '../../platform/i18n/es';

export type Dot = 'ok' | 'warn' | 'busy' | 'none';

export interface HeaderText {
  text: string;
  dot: Dot;
}

export function headerText(status: PlatformStatus, now: number = Date.now()): HeaderText {
  const { collection, sync } = status;
  if (sync.state === 'running') {
    // the first phase counts pages of the listing, which mean nothing to
    // the person; only the second counts records
    if (sync.phase === 'instances') return { text: t('coll.syncingReading'), dot: 'busy' };
    const counted = sync.done != null && sync.total != null && sync.total > 0;
    return {
      text: counted
        ? t('coll.syncing', { done: sync.done as number, total: sync.total as number })
        : t('coll.syncingStart'),
      dot: 'busy',
    };
  }
  const n = discos(collection.record_count ?? 0);
  switch (collection.state) {
    case 'current':
      return { text: t('coll.current', { discos: n, ago: ago(collection.synced_at, now) }).trim(), dot: 'ok' };
    case 'pending_changes':
      return collection.pending_adds == null
        ? { text: t('coll.pendingUnknown', { discos: n }), dot: 'warn' }
        : { text: plural('coll.pending', collection.pending_adds, { discos: n, k: collection.pending_adds }), dot: 'warn' };
    case 'incomplete':
      return { text: t('coll.incomplete', { discos: n }), dot: 'warn' };
    case 'changed_during_sync':
      return { text: t('coll.changed', { discos: n }), dot: 'warn' };
    default:
      return { text: t('coll.missing'), dot: 'none' };
  }
}

export type LineWhat = 'syncInterrupted' | 'syncChanged' | 'missing';

/** Which line (if any) the thread should carry for this status. */
export function lineFor(status: PlatformStatus): LineWhat | null {
  const { collection, sync } = status;
  if (sync.state === 'running') return null;
  if (collection.state === 'missing') return 'missing';
  if (sync.state === 'failed' || sync.state === 'partial' || collection.state === 'incomplete') {
    return 'syncInterrupted';
  }
  if (collection.state === 'changed_during_sync') return 'syncChanged';
  return null;
}
