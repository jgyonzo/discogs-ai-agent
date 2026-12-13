import { http, HttpResponse } from 'msw';
import { ME, status } from './fixtures';

export const api = (path: string) => `*${path}`;

export function apiError(statusCode: number, code: string, extra: Record<string, unknown> = {}) {
  return HttpResponse.json(
    { error: { code, message: `diagnostic text for ${code} — never shown`, ...extra } },
    { status: statusCode },
  );
}

/** A quiet server: empty thread, collection up to date. */
export const handlers = [
  http.get(api('/api/platform/v1/me'), () => HttpResponse.json(ME)),
  http.get(api('/api/platform/v1/status'), () => HttpResponse.json(status())),
  http.get(api('/api/chat/v1/history'), () =>
    HttpResponse.json({ entries: [], pending_plan: null, snapshot_state: 'complete' }),
  ),
  http.get(api('/api/scan/v1/session'), () => HttpResponse.json({ session_id: 's', entries: [] })),
  http.get(api('/api/collection/v1/status'), () =>
    HttpResponse.json({
      snapshot: null,
      collection_url: 'https://www.discogs.com/user/ana_dj/collection',
      sync: status().sync,
    }),
  ),
  http.get(api('/api/collection/v1/folders'), () =>
    HttpResponse.json({
      folders: [
        { folder_id: 1, name: 'Uncategorized', count: 380, is_scan_target: true },
        { folder_id: 3, name: 'Techno', count: 12, is_scan_target: false },
        { folder_id: 9, name: 'viaje', count: 1, is_scan_target: false },
      ],
    }),
  ),
  http.post(api('/api/scan/v1/skip'), () => HttpResponse.json({ status: 'skipped' })),
];
