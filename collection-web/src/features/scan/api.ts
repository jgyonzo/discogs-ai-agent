import { api } from '../../platform/api/client';
import type { AddResult, ScanResult, SessionLog, VersionsResult } from '../../platform/api/types';

export const scanApi = {
  scan(photo: File, signal?: AbortSignal) {
    const form = new FormData();
    form.append('photo', photo);
    return api.upload<ScanResult>('/api/scan/v1/scan', form, signal);
  },
  search: (q: string, signal?: AbortSignal) =>
    api.get<ScanResult>('/api/scan/v1/search', { q }, signal),
  masterVersions: (scanId: string, masterId: number) =>
    api.get<VersionsResult>('/api/scan/v1/master-versions', {
      scan_id: scanId,
      master_id: masterId,
    }),
  add: (scanId: string, releaseId: number, confirmDuplicate: boolean) =>
    api.post<AddResult>('/api/scan/v1/add', {
      scan_id: scanId,
      release_id: releaseId,
      confirm_duplicate: confirmDuplicate,
    }),
  skip: (scanId: string) =>
    api.post<{ status: string }>('/api/scan/v1/skip', { scan_id: scanId, release_id: null }),
  session: () => api.get<SessionLog>('/api/scan/v1/session'),
};
