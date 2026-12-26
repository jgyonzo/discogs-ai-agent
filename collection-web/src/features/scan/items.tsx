import { useEffect } from 'react';
import { t, type TextKey } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Card } from '../../platform/ui';
import type { ErrorData, HowData, MatchData, PhotoData, ProgressData } from './model';
import { HowToFind } from './HowToFind';
import { MatchCard } from './MatchCard';
import { Possibilities } from './Possibilities';

export function PhotoItem({ item }: ItemProps<PhotoData>) {
  const url = item.data.previewUrl;
  useEffect(() => () => URL.revokeObjectURL(url), [url]); // freed with the item
  return (
    <div className="flex justify-end">
      <img src={url} alt={t('scan.photoAlt')} className="max-h-48 max-w-[60%] rounded-bubble object-cover" />
    </div>
  );
}

export function ScanProgress({ item }: ItemProps<ProgressData>) {
  return (
    <p role="status" className="px-1 text-muted">
      {t(item.data.what === 'reading' ? 'scan.reading' : 'scan.searching')}
    </p>
  );
}

/** A failed identification never ends the flow — and says so once: one
 *  card with what happened and the ways forward. */
export function ScanError({ item }: ItemProps<ErrorData>) {
  if (item.data.code === 'section_disabled') {
    return (
      <Card tone="warn">
        <p role="alert">{t('error.sectionDisabled')}</p>
      </Card>
    );
  }
  const how: ItemProps<HowData>['item'] = {
    ...item,
    data: { scanId: null, reason: 'notThis', failure: item.data.code },
  };
  return <HowToFind item={how} last={false} />;
}

/** A suggestion, or — when nothing exact was found — a list to choose from. */
export function MatchItemView(props: ItemProps<MatchData>) {
  return props.item.data.possibilities ? <Possibilities {...props} /> : <MatchCard {...props} />;
}

export function ScanNote({ item }: ItemProps<{ textKey: TextKey }>) {
  return <p className="px-1 text-muted">{t(item.data.textKey)}</p>;
}
