import type { Candidate, DuplicateStatus } from '../../platform/api/types';
import {
  append,
  patchItem,
  slice,
  orderByTime,
  withSlice,
  type ThreadEvent,
  type ThreadItem,
  type ThreadState,
} from '../../platform/model';
import {
  INITIAL,
  LIVE,
  SCAN,
  type Editions,
  type HowData,
  type HowReason,
  type MatchData,
  type MatchItem,
  type PossibilitiesKind,
  type ScanSlice,
  type SessionData,
  type SessionItem,
  type SessionRow,
} from './model';
import type { Evidence } from './why';

const item = <K extends string, D>(id: string, kind: K, data: D): ThreadItem<K, D> => ({
  id,
  kind,
  section: SCAN,
  data,
});

export function scanSlice(state: ThreadState): ScanSlice {
  return slice(state, SCAN, INITIAL);
}

export function openSession(state: ThreadState): SessionItem | null {
  return (
    (state.items.find(
      (i) => i.kind === 'session' && (i.data as SessionData).open,
    ) as SessionItem | undefined) ?? null
  );
}

/** A match or a "¿Cómo lo buscamos?" the person has not resolved yet. */
export function unresolved(state: ThreadState): ThreadItem | null {
  return (
    state.items.find(
      (i) =>
        i.kind === 'howToFind' ||
        (i.kind === 'match' && (i.data as MatchData).state !== 'expired'),
    ) ?? null
  );
}

export function findMatch(state: ThreadState, scanId: string): MatchItem | null {
  return (
    (state.items.find(
      (i) => i.kind === 'match' && (i.data as MatchData).scanId === scanId,
    ) as MatchItem | undefined) ?? null
  );
}

function dropLive(state: ThreadState): ThreadState {
  return { ...state, items: state.items.filter((i) => !LIVE.includes(i.kind)) };
}

function patchSession(state: ThreadState, change: (data: SessionData) => SessionData): ThreadState {
  const session = openSession(state);
  if (!session) return state;
  return patchItem<SessionData>(state, session.id, change(session.data));
}

/** While a session is open its card sits right above the scan in progress,
 *  at the end of the thread. */
function arrange(state: ThreadState): ThreadState {
  const session = openSession(state);
  if (!session) return state;
  const rest = state.items.filter((i) => i.id !== session.id && !LIVE.includes(i.kind));
  const live = state.items.filter((i) => LIVE.includes(i.kind));
  return { ...state, items: [...rest, session, ...live] };
}

function countSkipped(state: ThreadState): ThreadState {
  return patchSession(state, (data) => ({ ...data, skipped: data.skipped + 1 }));
}

function setEditions(state: ThreadState, editions: Editions | null): ThreadState {
  return withSlice(state, SCAN, { ...scanSlice(state), editions });
}

function reduce(state: ThreadState, event: ThreadEvent): ThreadState {
  const current = scanSlice(state);
  switch (event.type) {
    case 'scan/photoChosen':
    case 'scan/searchStarted': {
      // starting over supersedes whatever was open; in a session an
      // unresolved suggestion counts as skipped — unless this is a name
      // search for that same record
      const pending = unresolved(state);
      let next = state;
      if (pending && event.type === 'scan/photoChosen' && !event.retryOf) next = countSkipped(next);
      next = dropLive(next);
      const fresh: ThreadItem[] = [];
      if (event.type === 'scan/photoChosen') {
        fresh.push(item(event.photoId as string, 'photo', { previewUrl: event.previewUrl as string }));
      }
      fresh.push(
        item(event.progressId as string, 'scanProgress', {
          what: event.type === 'scan/photoChosen' ? 'reading' : 'searching',
        }),
      );
      next = append(next, ...fresh);
      next = withSlice(next, SCAN, { token: event.token as string, editions: null });
      return arrange(next);
    }

    case 'scan/result': {
      if (event.token !== current.token) return state; // superseded: never shown
      const suggested = event.candidates as Candidate[];
      const possible = (event.possibilities as Candidate[] | undefined) ?? [];
      // never both: a list to choose from comes only without a suggestion
      const candidates = suggested.length > 0 ? suggested : possible;
      const scanId = event.scanId as string;
      let next = withSlice(state, SCAN, { ...current, token: null });
      next = { ...next, items: next.items.filter((i) => i.kind !== 'scanProgress') };
      if (candidates.length > 0) {
        const data: MatchData = {
          scanId,
          candidates,
          possibilities:
            suggested.length > 0
              ? null
              : ((event.possibilitiesKind as PossibilitiesKind | null | undefined) ?? 'looser_search'),
          pendingReleaseId: null,
          evidence: event.evidence as Evidence,
          fromPhoto: event.source === 'photo',
          moreMatches: Boolean(event.moreMatches),
          state: 'open',
          duplicate: null,
          othersKnown: null,
          fetched: null,
          errorCode: null,
        };
        return arrange(append(next, item(`match-${scanId}`, 'match', data)));
      }
      const fromPhoto = event.source === 'photo';
      const kinds = (event.evidenceKinds as string[]) ?? [];
      const reason: HowReason = !fromPhoto
        ? 'searchEmpty'
        : kinds.length === 0
          ? 'notRecognized'
          : 'nothingFound';
      const how: HowData = { scanId, reason, evidence: event.evidence as Evidence, fromPhoto };
      return arrange(append(next, item(`how-${scanId}`, 'howToFind', how)));
    }

    case 'scan/failed': {
      if (event.token !== current.token) return state;
      let next = withSlice(state, SCAN, { ...current, token: null });
      next = { ...next, items: next.items.filter((i) => i.kind !== 'scanProgress') };
      return arrange(
        append(next, item(`error-${event.token as string}`, 'scanError', { code: event.code as string })),
      );
    }

    case 'scan/addStarted': {
      const match = findMatch(state, event.scanId as string);
      return match
        ? patchItem<MatchData>(state, match.id, {
            state: 'adding',
            errorCode: null,
            pendingReleaseId: (event.releaseId as number | undefined) ?? null,
          })
        : state;
    }

    case 'scan/needsDuplicate': {
      const match = findMatch(state, event.scanId as string);
      return match
        ? patchItem<MatchData>(state, match.id, {
            state: 'needsDuplicateConfirm',
            duplicate: event.duplicate as DuplicateStatus,
          })
        : state;
    }

    case 'scan/addFailed': {
      const match = findMatch(state, event.scanId as string);
      return match
        ? patchItem<MatchData>(state, match.id, { state: 'open', errorCode: event.code as string })
        : state;
    }

    case 'scan/expired': {
      const match = findMatch(state, event.scanId as string);
      let next = setEditions(state, null);
      if (match) next = patchItem<MatchData>(next, match.id, { state: 'expired', errorCode: null });
      return next;
    }

    case 'scan/added': {
      const row = event.row as SessionRow;
      let next = setEditions(dropLive(state), null);
      if (openSession(next)) {
        next = patchSession(next, (data) => ({ ...data, rows: [...data.rows, row] }));
      } else {
        const data: SessionData = { open: true, rows: [row], skipped: 0 };
        next = append(next, item(`session-${event.scanId as string}`, 'session', data));
      }
      return arrange(next);
    }

    case 'scan/notThis': {
      const match = findMatch(state, event.scanId as string);
      if (!match) return state;
      const how: HowData = {
        scanId: match.data.scanId,
        reason: 'notThis',
        evidence: match.data.evidence,
        fromPhoto: match.data.fromPhoto,
      };
      const next = {
        ...state,
        items: state.items.map((i) =>
          i.id === match.id ? item(`how-${match.data.scanId}`, 'howToFind', how) : i,
        ),
      };
      return setEditions(next, null);
    }

    case 'scan/leftForLater': {
      const inSession = openSession(state) !== null;
      let next = setEditions(dropLive(state), null);
      if (inSession) return arrange(countSkipped(next));
      next = append(next, item(event.noteId as string, 'scanNote', { textKey: 'scan.later.done' }));
      return next;
    }

    // the person went back to talking: what was added so far is one closed
    // card, and the next add starts its own (it never drags this one down)
    case 'chat/send':
    case 'scan/sessionClosed': {
      if (!openSession(state)) return state;
      return patchSession(state, (data) => ({ ...data, open: false }));
    }

    case 'scan/resumed': {
      const rows = event.rows as SessionRow[];
      if (rows.length === 0) return state;
      const data: SessionData = { open: false, rows, skipped: 0 };
      const card: ThreadItem = { ...item('session-resumed', 'session', data) };
      if (typeof event.at === 'number') card.at = event.at;
      return { ...state, items: orderByTime([...state.items, card]) };
    }

    case 'scan/editionsOpen':
      return setEditions(state, {
        scanId: event.scanId as string,
        status: event.fetch ? 'loading' : 'ready',
        versions: (event.versions as Candidate[] | undefined) ?? [],
        total: (event.total as number | undefined) ?? 0,
        selected: null,
        errorCode: null,
      });

    case 'scan/editionsLoaded': {
      const editions = current.editions;
      if (!editions || editions.scanId !== event.scanId) return state;
      const versions = event.versions as Candidate[];
      const match = findMatch(state, editions.scanId);
      let next = setEditions(state, {
        ...editions,
        status: 'ready',
        versions,
        total: event.total as number,
      });
      if (match) {
        next = patchItem<MatchData>(next, match.id, {
          othersKnown: match.data.candidates.length - 1 + versions.length,
          fetched: { versions, total: event.total as number },
        });
      }
      return next;
    }

    case 'scan/editionsFailed': {
      const editions = current.editions;
      if (!editions || editions.scanId !== event.scanId) return state;
      return setEditions(state, { ...editions, status: 'failed', errorCode: event.code as string });
    }

    case 'scan/editionsSelect':
      return current.editions
        ? setEditions(state, { ...current.editions, selected: event.releaseId as number })
        : state;

    case 'scan/editionsClose':
      return setEditions(state, null);

    default:
      return state;
  }
}

export function scanReducer(state: ThreadState, event: ThreadEvent): ThreadState {
  return event.type.startsWith('scan/') || event.type === 'chat/send'
    ? reduce(state, event)
    : state;
}
