import { useApp, useThreadState } from '../../platform/app-context';
import { errorText } from '../../platform/api/errors';
import type { Candidate } from '../../platform/api/types';
import { t } from '../../platform/i18n/es';
import { Button, ExternalIcon, IconLink, LinkButton, Row, Sheet, Thumb } from '../../platform/ui';
import { addCandidate, closeEditions, openEditions } from './actions';
import { physicalFirst } from './model';
import { findMatch, scanSlice } from './reducer';
import { catnoBacked, labelBacked, type Evidence } from './why';

const LABELS_SHOWN = 2;

/** Discogs lists every company involved, often several times over; a
 *  person tells editions apart by the first one or two. */
export function labelNames(candidate: Candidate): string {
  const names = (candidate.labels ?? [])
    .flatMap((label) => label.split(', '))
    .map((name) => name.trim())
    .filter(Boolean);
  return [...new Set(names)].slice(0, LABELS_SHOWN).join(', ');
}

/** Only what tells this edition apart from the suggested one. */
export function differences(candidate: Candidate, suggested: Candidate): string[] {
  const out: string[] = [];
  if (candidate.year && candidate.year !== suggested.year) out.push(candidate.year);
  if (candidate.country && candidate.country !== suggested.country) out.push(candidate.country);
  const labels = labelNames(candidate);
  if (labels && labels !== labelNames(suggested)) out.push(labels);
  // Discogs writes "none" for editions without a catalog number
  const catno = candidate.catno && candidate.catno.toLowerCase() !== 'none' ? candidate.catno : null;
  if (catno && catno !== suggested.catno) out.push(catno);
  const formats = (candidate.formats ?? []).join(', ');
  if (formats && formats !== (suggested.formats ?? []).join(', ')) out.push(formats);
  return out;
}

function matchesPhoto(evidence: Evidence, candidate: Candidate): boolean {
  return catnoBacked(evidence, candidate) || labelBacked(evidence, candidate);
}

export function EditionsSheet() {
  const app = useApp();
  const state = useThreadState();
  const editions = scanSlice(state).editions;
  const match = editions ? findMatch(state, editions.scanId) : null;
  if (!editions || !match) return null;

  const [suggested, ...alternatives] = match.data.candidates;
  // the suggestion first; then the editions a record in the hand can be
  const all = [suggested, ...physicalFirst([...alternatives, ...editions.versions])];
  const selected = all.find((c) => c.release_id === editions.selected) ?? null;
  const others = all.length - 1;
  const owned = selected?.duplicate.state === 'in_collection';
  const busy = match.data.state === 'adding';

  let note: string | null = null;
  if (editions.status === 'loading') note = t('scan.editions.loading');
  else if (editions.status === 'failed') note = t('scan.editions.failed');
  else if (editions.versions.length === 0 && suggested.master_id != null) {
    note = t(editions.total > 0 ? 'scan.editions.allShown' : 'scan.editions.none');
  } else if (editions.total > all.length) {
    note = t('scan.editions.showing', { n: all.length, total: editions.total });
  }

  return (
    <Sheet
      title={t('scan.editions.title')}
      closeLabel={t('scan.editions.close')}
      onClose={() => closeEditions(app)}
      footer={
        <Button
          variant="primary"
          full
          disabled={!selected || busy}
          onClick={() => selected && void addCandidate(app, editions.scanId, selected)}
        >
          {t(owned ? 'scan.editions.addCopy' : 'scan.editions.add')}
        </Button>
      }
    >
      <ul className="flex flex-col gap-1">
        {all.map((candidate, index) => {
          const diff = index === 0 ? [] : differences(candidate, suggested);
          const lines =
            index === 0
              ? t('scan.editions.suggested')
              : diff.length > 0
                ? diff.join(' · ')
                : t('scan.editions.unknown');
          return (
            <li key={candidate.release_id} className="flex items-center gap-1">
              <div className="min-w-0 flex-1">
              <Row
                selected={candidate.release_id === editions.selected}
                label={`${t('scan.editions.choose')}: ${candidate.title} · ${lines}`}
                onClick={() =>
                  app.dispatch({ type: 'scan/editionsSelect', releaseId: candidate.release_id })
                }
              >
                <Thumb url={candidate.thumb_url} alt="" />
                <span className="min-w-0 flex-1">
                  <span className="line-clamp-2 break-words">{lines}</span>
                  {candidate.digital_only ? (
                    <span className="block text-sm text-faint">{t('scan.editions.digital')}</span>
                  ) : null}
                  {matchesPhoto(match.data.evidence, candidate) ? (
                    <span className="block text-sm text-ok">{t('scan.why.matchesPhoto')}</span>
                  ) : null}
                </span>
              </Row>
              </div>
              {candidate.release_page_url ? (
                <IconLink href={candidate.release_page_url} label={t('scan.match.seeOnDiscogs')}>
                  <ExternalIcon />
                </IconLink>
              ) : null}
            </li>
          );
        })}
      </ul>
      {note ? (
        <p role="status" className="px-2 py-3 text-sm text-muted">
          {note}
        </p>
      ) : null}
      {editions.status === 'failed' ? (
        <div className="px-2 pb-2">
          <p className="pb-2 text-sm text-danger">{t(errorText(editions.errorCode ?? 'unknown'))}</p>
          <Button onClick={() => void openEditions(app, editions.scanId)}>{t('error.retry')}</Button>
        </div>
      ) : null}
      {suggested.master_page_url ? (
        <div className="px-2 pb-2">
          <LinkButton href={suggested.master_page_url}>{t('scan.editions.allOnDiscogs')}</LinkButton>
        </div>
      ) : null}
      {others === 0 && editions.status === 'ready' && suggested.master_id == null ? (
        <p className="px-2 py-3 text-sm text-muted">{t('scan.editions.none')}</p>
      ) : null}
    </Sheet>
  );
}
