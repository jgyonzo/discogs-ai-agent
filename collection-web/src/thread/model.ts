// The thread's own vocabulary. Shared types live in platform/model so that
// sections can use them without importing the thread.
export type {
  ThreadItem,
  ThreadState,
  ThreadEvent,
  ComposerMode,
  ComposerContribution,
} from '../platform/model';

export const GREETING_ID = 'greeting';
export const EMPTY_THREAD = { items: [], slices: {} };
