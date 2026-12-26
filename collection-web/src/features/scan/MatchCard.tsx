import { useApp, useThreadState } from '../../platform/app-context';
import { errorText } from '../../platform/api/errors';
import type { Candidate, DuplicateStatus } from '../../platform/api/types';
import { plural, t } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card, LinkButton, Thumb } from '../../platform/ui';
import { addCandidate, notThis, openEditions } from './actions';
import { needsALook, onlyDigital, type MatchData } from './model';
import { ReadValuesToggle } from './ReadValues';
import { openSession } from './reducer';
import { whySuggested } from './why';

export function ownershipText(duplicate: DuplicateStatus): string | null {
  if (duplicate.state === 'in_collection') {
    if (duplicate.added_this_session && duplicate.copies <= 1) return t('scan.match.ownedThisSession');
    return plural('scan.match.owned', Math.max(1, duplicate.copies));
  }
  if (duplicate.state === 'unknown') return t('scan.match.ownershipUnknown');
  return null;
}

export function describe(candidate: Candidate): string[] {
  return [
    [candidate.year, candidate.country].filter(Boolean).join(' · '),
    [(candidate.formats ?? []).join(', '), (candidate.labels ?? []).join(', '), candidate.catno]
      .filter(Boolean)
      .join(' · '),
  ].filter((line) => line !== '');
}

export function MatchCard({ item }: ItemProps<MatchData>) {
  const app = useApp();
  const compact = openSession(useThreadState()) !== null;
  const { scanId, candidates, evidence, state, moreMatches, othersKnown, errorCode } = item.data;
  const candidate = candidates[0];
  const duplicate = item.data.duplicate ?? candidate.duplicate;
  const owned = duplicate.state === 'in_collection' || state === 'needsDuplicateConfirm';
  const why = whySuggested(evidence, candidate);
  const unverified = needsALook(item.data, candidate);
  const ownership = ownershipText(duplicate);
  const hasOthers = candidates.length > 1 || candidate.master_id != null;
  const busy = state === 'adding';

  if (state === 'expired') {
    return (
      <Card>
        <p className="text-muted">{t('scan.match.expired')}</p>
      </Card>
    );
  }

  return (
    <Card>
      <p className="text-sm text-muted">{t(unverified ? 'scan.match.leadUnverified' : 'scan.match.lead')}</p>
      <div className="mt-2 flex gap-3">
        <Thumb url={candidate.thumb_url} alt={t('scan.match.coverAlt')} size={compact ? 'md' : 'lg'} />
        <div className="min-w-0 flex-1">
          <p className="font-semibold leading-snug">{candidate.title}</p>
          {describe(candidate).map((line) => (
            <p key={line} className="text-sm text-muted">
              {line}
            </p>
          ))}
          {why ? <p className="mt-1 text-sm text-ok">{t(why)}</p> : null}
          {unverified ? (
            <p data-testid="unverified" className="mt-1 text-sm text-accent">
              {t('scan.match.unverified')}
            </p>
          ) : null}
        </div>
      </div>
      {ownership ? (
        <p
          data-testid="ownership"
          className={`mt-2 inline-block rounded-pill px-3 py-1 text-sm ${owned ? 'bg-accent/20 text-accent' : 'text-muted'}`}
        >
          {ownership}
        </p>
      ) : null}
      {onlyDigital(candidates) ? (
        <p data-testid="only-digital" className="mt-2 text-sm text-accent">
          {t('scan.match.onlyDigital')}
        </p>
      ) : null}
      {errorCode ? (
        <p role="alert" className="mt-2 text-sm text-danger">
          {t(errorText(errorCode))}
        </p>
      ) : null}
      <div className="mt-3 flex flex-col gap-2">
        <Button variant="primary" full disabled={busy} onClick={() => void addCandidate(app, scanId, candidate)}>
          {busy ? t('scan.match.adding') : t(owned ? 'scan.match.addCopy' : 'scan.match.add')}
        </Button>
        <div className="flex gap-2">
          {hasOthers ? (
            <Button full disabled={busy} onClick={() => void openEditions(app, scanId)}>
              {othersKnown === null
                ? t('scan.match.others')
                : t('scan.match.othersCount', { n: othersKnown })}
            </Button>
          ) : null}
          <Button full disabled={busy} onClick={() => notThis(app, scanId)}>
            {t('scan.match.notThis')}
          </Button>
        </div>
        {candidate.release_page_url ? (
          <LinkButton href={candidate.release_page_url}>{t('scan.match.seeOnDiscogs')}</LinkButton>
        ) : null}
        {moreMatches ? <p className="text-xs text-faint">{t('scan.match.more')}</p> : null}
        {item.data.fromPhoto ? <ReadValuesToggle evidence={evidence} /> : null}
      </div>
    </Card>
  );
}
