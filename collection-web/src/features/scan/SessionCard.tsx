import { useApp } from '../../platform/app-context';
import { plural, t } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card, CheckIcon, Thumb } from '../../platform/ui';
import { OPEN_CAMERA, finishSession } from './actions';
import type { SessionData } from './model';

export function sessionSummary(data: SessionData): string {
  const added = data.rows.filter((row) => row.kind === 'added').length;
  const skipped = data.skipped + data.rows.filter((row) => row.kind === 'unrecognized').length;
  return t('scan.session.summary', {
    added: plural('scan.session.added', added),
    skipped: plural('scan.session.skipped', skipped),
  });
}

/** One card for a whole stack of records, however many. */
export function SessionCard({ item }: ItemProps<SessionData>) {
  const app = useApp();
  const { open, rows } = item.data;
  return (
    <Card label={t(open ? 'scan.session.open' : 'scan.session.closed')}>
      <div className="flex items-baseline justify-between gap-2">
        <p className="font-semibold">{t(open ? 'scan.session.open' : 'scan.session.closed')}</p>
        <p data-testid="session-summary" className="text-sm text-muted">
          {sessionSummary(item.data)}
        </p>
      </div>
      <ul className="mt-2 flex flex-col gap-1">
        {rows.map((row, index) =>
          row.kind === 'added' ? (
            <li key={index} className="flex min-h-touch items-center gap-3">
              <Thumb url={row.thumbUrl} alt="" />
              <div className="min-w-0 flex-1">
                <p className="truncate">{row.title}</p>
                <p className="truncate text-sm text-muted">
                  {[row.meta, row.extraCopy ? t('scan.session.extraCopy') : ''].filter(Boolean).join(' · ')}
                </p>
              </div>
              <span className="text-ok" role="img" aria-label={t('scan.session.addedMark')}>
                <CheckIcon />
              </span>
            </li>
          ) : (
            <li key={index} className="flex min-h-touch items-center justify-between gap-3 text-muted">
              <span>{t('scan.session.unrecognized')}</span>
              {open ? (
                <Button variant="chip" onClick={() => app.commands.run(OPEN_CAMERA, { retry: true })}>
                  {t('scan.session.retry')}
                </Button>
              ) : null}
            </li>
          ),
        )}
      </ul>
    </Card>
  );
}

/** Replaces the text field while a session is open. */
export function SessionComposer() {
  const app = useApp();
  return (
    <div className="flex w-full gap-2">
      <div className="flex-1">
        <Button variant="primary" full onClick={() => app.commands.run(OPEN_CAMERA)}>
          {t('scan.session.next')}
        </Button>
      </div>
      <Button onClick={() => void finishSession(app)}>{t('scan.session.finish')}</Button>
    </div>
  );
}
