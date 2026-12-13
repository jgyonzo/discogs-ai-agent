import { api } from '../../platform/api/client';
import type {
  Folders,
  History,
  MessageReply,
  PlanConfirmed,
  PlanFromScans,
} from '../../platform/api/types';

export const chatApi = {
  send: (text: string) => api.post<MessageReply>('/api/chat/v1/messages', { text }),
  history: () => api.get<History>('/api/chat/v1/history'),
  confirm: (planId: string) =>
    api.post<PlanConfirmed>('/api/chat/v1/plan/confirm', { plan_id: planId }),
  cancel: (planId: string) => api.post<unknown>('/api/chat/v1/plan/cancel', { plan_id: planId }),
  planFromScans: (scanIds: string[], folder: string, create: boolean) =>
    api.post<PlanFromScans>('/api/chat/v1/plan/from-scans', {
      scan_ids: scanIds,
      target_folder_name: folder,
      create_if_missing: create,
    }),
  /** The user's folders, for choosing a destination. */
  folders: () => api.get<Folders>('/api/collection/v1/folders'),
};
