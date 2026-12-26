import type {
  Candidate,
  Me,
  PendingPlan,
  PlatformStatus,
  ScanResult,
} from '../../src/platform/api/types';

export const ME: Me = {
  user: { id: 'local', display_name: 'ana_dj', discogs_username: 'ana_dj' },
  sections: ['scan', 'chat', 'collection'],
  mode: 'local',
  api: { scan: 1, chat: 1, collection: 1, platform: 1 },
};

export function status(
  collection: Partial<PlatformStatus['collection']> = {},
  sync: Partial<PlatformStatus['sync']> = {},
): PlatformStatus {
  return {
    collection: {
      state: 'current',
      record_count: 402,
      synced_at: new Date(Date.now() - 2 * 3600 * 1000).toISOString(),
      pending_adds: 0,
      ...collection,
    },
    sync: { state: 'idle', phase: null, done: null, total: null, warnings: [], error: null, finished_at: null, ...sync },
  };
}

export function candidate(releaseId: number, over: Partial<Candidate> = {}): Candidate {
  return {
    release_id: releaseId,
    title: `Artista ${releaseId} - Disco ${releaseId}`,
    year: '1998',
    country: 'Germany',
    formats: ['Vinyl, 12"'],
    labels: ['Perlon'],
    catno: 'PERL 15',
    thumb_url: null,
    discogs_uri: null,
    master_id: 5001,
    release_page_url: `https://www.discogs.com/release/${releaseId}`,
    master_page_url: 'https://www.discogs.com/master/5001',
    duplicate: { state: 'not_in_collection', copies: 0, added_this_session: false, reason: null },
    agreement: 'agrees',
    digital_only: false,
    ...over,
  };
}

export function scanResult(scanId: string, candidates: Candidate[], over: Partial<ScanResult> = {}): ScanResult {
  return {
    scan_id: scanId,
    source: 'photo',
    evidence_summary: { kinds: ['catno'], fields: { catno: 'perl-15', label: 'Perlon' } },
    candidates,
    more_matches: false,
    message: null,
    possibilities: [],
    possibilities_kind: null,
    ...over,
  };
}

/** A scan that found nothing exact and offers a list to choose from. */
export function possibilitiesResult(
  scanId: string,
  possibilities: Candidate[],
  kind: 'looser_search' | 'label_only' = 'looser_search',
  over: Partial<ScanResult> = {},
): ScanResult {
  return scanResult(scanId, [], {
    evidence_summary: {
      kinds: ['artist_title', 'text', 'title_label'],
      fields: { artist: 'Pavel Iuding', title: 'Days Gone By', label: 'Quality Vibe Records' },
    },
    message: 'No Discogs release matched what the photo shows.',
    possibilities: possibilities.map((entry) => ({ ...entry, agreement: 'unverified' as const })),
    possibilities_kind: kind,
    ...over,
  });
}

export function plan(over: Partial<PendingPlan> = {}): PendingPlan {
  return {
    plan_id: 'plan-1',
    target_folder: 'Techno',
    target_folder_name: 'Techno',
    creates_folder: false,
    move_count: 2,
    moves: ['Artista - Uno', 'Artista - Dos'],
    ...over,
  };
}
