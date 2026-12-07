import type { Block, FolderView, MoveOutcome, PendingPlan } from '../../platform/api/types';
import type { TextKey } from '../../platform/i18n/es';

export const CHAT = 'chat';

export interface UserData {
  text: string;
  delivery: 'sent' | 'sending' | 'failed';
}
export interface AgentData {
  text: string;
  blocks: Block[];
}
export interface PlanData {
  plan: PendingPlan;
  state: 'proposed' | 'executing';
  errorCode: string | null;
}
export interface PlanResultData {
  targetFolder: string;
  moves: MoveOutcome[];
}
export interface OfferData {
  scanIds: string[];
}
export interface ErrorData {
  code: string;
}
export interface NoteData {
  textKey: TextKey;
}

export interface Picker {
  offerId: string;
  scanIds: string[];
  status: 'loading' | 'ready' | 'working';
  folders: FolderView[];
  errorCode: string | null;
}

export interface ChatSlice {
  picker: Picker | null;
}
export const INITIAL: ChatSlice = { picker: null };

/** Discogs' own name for folder 1, shown in the app's words. */
export function isUncategorized(name: string | null | undefined, id?: number | null): boolean {
  return id === 1 || name === 'Uncategorized';
}
