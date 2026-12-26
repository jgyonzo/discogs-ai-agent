// Error code → what the person reads. The app never shows a code or the
// server's own message; an unknown code gets the generic wording.
import type { TextKey } from '../i18n/es';
import { ApiError, NetworkError } from './client';

export const ERROR_TEXT: Record<string, TextKey> = {
  network: 'error.network',
  chat_busy: 'error.chatBusy',
  chat_error: 'error.chatFailed',
  empty_message: 'error.emptyMessage',
  superseded: 'error.scanExpired',
  unknown_master: 'error.scanExpired',
  unknown_candidate: 'error.scanExpired',
  unknown_scan: 'error.scanExpired',
  journal_error: 'error.notSaved',
  sync_already_running: 'error.syncRunning',
  no_pending_plan: 'error.planGone',
  plan_mismatch: 'error.planGone',
  folder_not_found: 'error.folderNotFound',
  invalid_target_folder: 'error.folderInvalid',
  no_scans_resolved: 'error.nothingToMove',
  discogs_error: 'error.discogs',
  discogs_unavailable: 'error.discogs',
  section_disabled: 'error.sectionDisabled',
  vision_unavailable: 'error.photoNotRead',
  vision_timeout: 'error.photoTimeout',
  vision_unreadable: 'error.photoUnreadable',
  unsupported_media_type: 'error.notAPhoto',
  image_too_large: 'error.photoTooBig',
  empty_query: 'error.emptySearch',
  add_failed: 'error.addFailed',
  unknown: 'error.generic',
};

export function errorCode(error: unknown): string {
  if (error instanceof NetworkError) return 'network';
  if (error instanceof ApiError) return error.code;
  return 'unknown';
}

export function errorText(code: string): TextKey {
  return ERROR_TEXT[code] ?? 'error.generic';
}
