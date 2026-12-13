import type { PlatformStatus } from '../../platform/api/types';
import {
  STATUS_EVENT,
  append,
  slice,
  withSlice,
  type ThreadEvent,
  type ThreadItem,
  type ThreadState,
} from '../../platform/model';
import { lineFor, type LineWhat } from './headerText';

export const COLLECTION = 'collection';
export const LINE_ID = 'collection-line';

export interface LineData {
  what: LineWhat;
  done: number | null;
  total: number | null;
  errorCode: string | null;
}

interface Slice {
  /** The situation the current line stands for; a new one moves the line. */
  key: string | null;
}

function line(data: LineData): ThreadItem<'statusLine', LineData> {
  return { id: LINE_ID, kind: 'statusLine', section: COLLECTION, data };
}

/** At most ONE line about the collection lives in the thread. */
export function collectionReducer(state: ThreadState, event: ThreadEvent): ThreadState {
  if (event.type === 'collection/syncError') {
    return {
      ...state,
      items: state.items.map((i) =>
        i.id === LINE_ID ? { ...i, data: { ...(i.data as LineData), errorCode: event.code as string } } : i,
      ),
    };
  }
  if (event.type !== STATUS_EVENT) return state;
  const status = event.status as PlatformStatus;
  const what = lineFor(status);
  const key = what ? `${what}:${status.sync.finished_at ?? ''}` : null;
  const current = slice<Slice>(state, COLLECTION, { key: null });
  if (key === current.key) return state;
  let next: ThreadState = { ...state, items: state.items.filter((i) => i.id !== LINE_ID) };
  if (what) {
    next = append(
      next,
      line({ what, done: status.sync.done ?? null, total: status.sync.total ?? null, errorCode: null }),
    );
  }
  return withSlice(next, COLLECTION, { key });
}
