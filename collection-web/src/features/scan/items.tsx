import { useEffect } from 'react';
import { useApp } from '../../platform/app-context';
import { errorText } from '../../platform/api/errors';
import { t, type TextKey } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card } from '../../platform/ui';
import { OPEN_CAMERA } from './actions';
import type { ErrorData, HowData, PhotoData, ProgressData } from './model';
import { HowToFind } from './HowToFind';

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

/** A failed identification never ends the flow: retry or search by name. */
export function ScanError({ item }: ItemProps<ErrorData>) {
  const app = useApp();
  const how: ItemProps<HowData>['item'] = {
    ...item,
    data: { scanId: null, reason: 'notThis' },
  };
  if (item.data.code === 'section_disabled') {
    return (
      <Card tone="warn">
        <p role="alert">{t('error.sectionDisabled')}</p>
      </Card>
    );
  }
  return (
    <div className="flex flex-col gap-2">
      <Card tone="warn">
        <p role="alert">{t(errorText(item.data.code))}</p>
        <div className="mt-2">
          <Button onClick={() => app.commands.run(OPEN_CAMERA, { retry: true })}>{t('error.retry')}</Button>
        </div>
      </Card>
      <HowToFind item={how} last={false} />
    </div>
  );
}

export function ScanNote({ item }: ItemProps<{ textKey: TextKey }>) {
  return <p className="px-1 text-muted">{t(item.data.textKey)}</p>;
}
