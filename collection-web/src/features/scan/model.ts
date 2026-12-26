import type { Candidate, DuplicateStatus } from '../../platform/api/types';
import type { ThreadItem } from '../../platform/model';
import type { Evidence } from './why';

export const SCAN = 'scan';

export type MatchState = 'open' | 'adding' | 'needsDuplicateConfirm' | 'expired';

export interface MatchData {
  scanId: string;
  candidates: Candidate[];
  evidence: Evidence;
  /** The scan came from a photo (not from a typed search). */
  fromPhoto: boolean;
  moreMatches: boolean;
  state: MatchState;
  /** Ownership the server reported when it refused a first add. */
  duplicate: DuplicateStatus | null;
  /** How many other editions exist, once the list was fetched. */
  othersKnown: number | null;
  /** The other editions, kept once fetched: the server never sends the
   *  same edition twice for one search, so asking again would come back
   *  empty. */
  fetched: { versions: Candidate[]; total: number } | null;
  errorCode: string | null;
}

export type HowReason = 'notThis' | 'notRecognized' | 'nothingFound' | 'searchEmpty';
export interface HowData {
  scanId: string | null;
  reason: HowReason;
}

export type SessionRow =
  | { kind: 'added'; scanId: string; title: string; meta: string; thumbUrl: string | null; extraCopy: boolean };

export interface SessionData {
  open: boolean;
  rows: SessionRow[];
  skipped: number;
}

export interface PhotoData {
  previewUrl: string;
}
export interface ProgressData {
  what: 'reading' | 'searching';
}
export interface ErrorData {
  code: string;
}

export interface Editions {
  scanId: string;
  status: 'loading' | 'ready' | 'failed';
  versions: Candidate[];
  total: number;
  selected: number | null;
  errorCode: string | null;
}

export interface ScanSlice {
  /** Identifies the identification in flight; late results are dropped. */
  token: string | null;
  editions: Editions | null;
}

export const INITIAL: ScanSlice = { token: null, editions: null };

/** Items that belong to the scan being worked on right now. */
export const LIVE = ['photo', 'scanProgress', 'match', 'howToFind', 'scanError'];

export type MatchItem = ThreadItem<'match', MatchData>;
export type SessionItem = ThreadItem<'session', SessionData>;

/** The server could not compare this result with what it read from the
 *  photo: the person should look before adding. A typed search has no
 *  photo to compare with, so it never says this. */
export function needsALook(match: Pick<MatchData, 'fromPhoto'>, candidate: Candidate): boolean {
  return match.fromPhoto && candidate.agreement === 'unverified';
}

export function candidateMeta(candidate: Candidate): string {
  return [candidate.year, candidate.country].filter(Boolean).join(' · ');
}
