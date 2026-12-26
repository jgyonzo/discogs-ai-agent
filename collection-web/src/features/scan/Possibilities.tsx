import { useApp } from '../../platform/app-context';
import { errorText } from '../../platform/api/errors';
import type { Candidate } from '../../platform/api/types';
import { t, type TextKey } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card, ExternalIcon, IconLink, Thumb } from '../../platform/ui';
import { addCandidate, notThis } from './actions';
import { labelNames } from './EditionsSheet';
import { ownershipText } from './MatchCard';
import type { MatchData } from './model';
import { ReadValues } from './ReadValues';

/** What tells one entry from the next, short enough to scan eight of them:
 *  Discogs lists every company involved, often several times over. */
export function summary(candidate: Candidate): string[] {
  return [
    [candidate.year, candidate.country].filter(Boolean).join(' · '),
    [labelNames(candidate), candidate.catno, (candidate.formats ?? []).slice(0, 2).join(', ')]
      .filter(Boolean)
      .join(' · '),
  ].filter((line) => line !== '');
}

function heading(data: MatchData): TextKey {
  if (data.possibilities === 'label_only') return 'scan.possible.labelOnly';
  return data.fromPhoto ? 'scan.possible.looser' : 'scan.possible.typed';
}

/** Nothing exact was found: a list to choose from. No entry is suggested,
 *  so none can be added without picking it. */
export function Possibilities({ item }: ItemProps<MatchData>) {
  const app = useApp();
  const { scanId, candidates, state, moreMatches, errorCode, pendingReleaseId } = item.data;
  const busy = state === 'adding';
  // said once for the list, not on every entry
  const ownershipUnknown = candidates.some((candidate) => candidate.duplicate.state === 'unknown');

  if (state === 'expired') {
    return (
      <Card>
        <p className="text-muted">{t('scan.match.expired')}</p>
      </Card>
    );
  }

  return (
    <Card>
      <p className="font-semibold">{t(heading(item.data))}</p>
      <ul className="mt-2 flex flex-col gap-3">
        {candidates.map((candidate) => {
          const asked = state === 'needsDuplicateConfirm' && pendingReleaseId === candidate.release_id;
          const duplicate = asked && item.data.duplicate ? item.data.duplicate : candidate.duplicate;
          const owned = duplicate.state === 'in_collection' || asked;
          const ownership = duplicate.state === 'unknown' ? null : ownershipText(duplicate);
          return (
            <li key={candidate.release_id} data-testid="possibility" aria-label={candidate.title}>
              <div className="flex gap-3">
                <Thumb url={candidate.thumb_url} alt="" size="md" />
                <div className="min-w-0 flex-1">
                  <p className="font-semibold leading-snug">{candidate.title}</p>
                  {summary(candidate).map((line) => (
                    <p key={line} className="text-sm text-muted">
                      {line}
                    </p>
                  ))}
                  {candidate.digital_only ? (
                    <p className="text-sm text-faint">{t('scan.possible.digital')}</p>
                  ) : null}
                  {ownership ? (
                    <p className={`text-sm ${owned ? 'text-accent' : 'text-muted'}`}>{ownership}</p>
                  ) : null}
                </div>
                {candidate.release_page_url ? (
                  <IconLink href={candidate.release_page_url} label={t('scan.match.seeOnDiscogs')}>
                    <ExternalIcon />
                  </IconLink>
                ) : null}
              </div>
              <div className="mt-1">
                <Button full disabled={busy} onClick={() => void addCandidate(app, scanId, candidate)}>
                  {busy && pendingReleaseId === candidate.release_id
                    ? t('scan.match.adding')
                    : t(owned ? 'scan.possible.addCopy' : 'scan.possible.add')}
                </Button>
              </div>
            </li>
          );
        })}
      </ul>
      {errorCode ? (
        <p role="alert" className="mt-2 text-sm text-danger">
          {t(errorText(errorCode))}
        </p>
      ) : null}
      {ownershipUnknown ? (
        <p data-testid="ownership-unknown" className="mt-2 text-sm text-muted">
          {t('scan.possible.ownershipUnknown')}
        </p>
      ) : null}
      {moreMatches ? <p className="mt-2 text-xs text-faint">{t('scan.match.more')}</p> : null}
      {item.data.fromPhoto ? (
        <div className="mt-3">
          <ReadValues evidence={item.data.evidence} />
        </div>
      ) : null}
      <div className="mt-3">
        <Button full disabled={busy} onClick={() => notThis(app, scanId)}>
          {t('scan.possible.none')}
        </Button>
      </div>
    </Card>
  );
}
