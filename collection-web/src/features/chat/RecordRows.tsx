import { useState } from 'react';
import type { RecordsBlock } from '../../platform/api/types';
import { plural, t } from '../../platform/i18n/es';
import { Button, Row, Thumb } from '../../platform/ui';
import { isUncategorized } from './model';

/** Records as rows. Every value comes from the server's block; the whole
 *  row opens the record's page at the address the server sent. */
export const FIRST = 5;
export const STEP = 20;

export function RecordRows({ block }: { block: RecordsBlock }) {
  const all = block.rows ?? [];
  // a long list never floods the thread: a few rows, more on request
  const [shown, setShown] = useState(FIRST);
  const rows = all.slice(0, shown);
  const left = all.length - rows.length;
  return (
    <div className="mt-2 rounded-card border border-line bg-surface p-1">
      <ul className="flex flex-col">
        {rows.map((row) => {
          const folder = isUncategorized(row.folder, row.folder_id)
            ? t('folders.uncategorized')
            : (row.folder ?? '');
          const meta = [row.year ? String(row.year) : t('chat.rows.noYear'), folder]
            .filter(Boolean)
            .join(' · ');
          return (
            <li key={row.instance_id}>
              <Row href={row.release_url}>
                <Thumb url={row.thumb_url} alt={t('chat.rows.coverAlt')} />
                <span className="min-w-0 flex-1">
                  <span className="block truncate">
                    {[(row.artists ?? []).join(', '), row.title].filter(Boolean).join(' — ')}
                  </span>
                  <span className="block truncate text-sm text-muted">{meta}</span>
                </span>
              </Row>
            </li>
          );
        })}
      </ul>
      {left > 0 ? (
        <p className="px-2 py-1 text-sm text-muted">
          {t('chat.rows.showing', { n: rows.length, total: block.count })}
        </p>
      ) : block.count > all.length ? (
        // the answer listed only some of the matches: say how many are
        // missing instead of a bare "1 de 10"
        <p className="px-2 py-1 text-sm text-muted">
          {plural('chat.rows.notListed', block.count - all.length)}
        </p>
      ) : null}
      {left > 0 ? (
        <div className="px-1 pb-1">
          <Button full onClick={() => setShown(shown + STEP)}>
            {t('chat.rows.more', { n: Math.min(STEP, left) })}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
