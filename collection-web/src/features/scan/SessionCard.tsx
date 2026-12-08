import { useApp, useCommandAvailable } from '../../platform/app-context';
import { plural, t } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card, CheckIcon, Thumb } from '../../platform/ui';
import { MOVE_SCANNED } from './actions';
import type { SessionData } from './model';

export function sessionSummary(data: SessionData): string {
  const added = plural('scan.session.added', data.rows.length);
  // nothing left out: nothing to say about it
  return data.skipped > 0
    ? t('scan.session.summary', { added, skipped: plural('scan.session.skipped', data.skipped) })
    : added;
}

/** One card for a whole stack of records, however many. */
export function SessionCard({ item }: ItemProps<SessionData>) {
  const app = useApp();
  const { open, rows } = item.data;
  const scanIds = rows.map((row) => row.scanId);
  // moving belongs to another section: offered only when it is around
  const canMove = useCommandAvailable(MOVE_SCANNED) && scanIds.length > 0;
  const move = () => {
    // this stack is done; a suggestion still showing below stays usable
    app.dispatch({ type: 'scan/sessionClosed' });
    app.commands.run(MOVE_SCANNED, { scanIds });
  };
  return (
    <Card label={t(open ? 'scan.session.open' : 'scan.session.closed')}>
      <div className="flex items-baseline justify-between gap-2">
        <p className="font-semibold">{t(open ? 'scan.session.open' : 'scan.session.closed')}</p>
        <p data-testid="session-summary" className="text-sm text-muted">
          {sessionSummary(item.data)}
        </p>
      </div>
      <ul className="mt-2 flex flex-col gap-1">
        {rows.map((row, index) => (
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
        ))}
      </ul>
      {canMove ? (
        <div className="mt-2">
          <Button full onClick={move}>
            {plural('scan.session.move', scanIds.length)}
          </Button>
        </div>
      ) : null}
    </Card>
  );
}
