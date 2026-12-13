import { api } from '../../platform/api/client';
import type { CollectionStatus, Folders } from '../../platform/api/types';

export const collectionApi = {
  status: () => api.get<CollectionStatus>('/api/collection/v1/status'),
  sync: () => api.post<{ status: string }>('/api/collection/v1/sync'),
  folders: () => api.get<Folders>('/api/collection/v1/folders'),
};
