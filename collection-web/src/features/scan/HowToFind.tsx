import { useState, type FormEvent } from 'react';
import { useApp } from '../../platform/app-context';
import { errorText } from '../../platform/api/errors';
import { t, type TextKey } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card } from '../../platform/ui';
import { OPEN_CAMERA, canRetry, leaveForLater, retryLast, searchByName } from './actions';
import type { HowData, HowReason } from './model';
import { ReadValues, nameFromReading, readValues } from './ReadValues';

const TITLE: Record<HowReason, TextKey> = {
  notThis: 'scan.how.notThis',
  notRecognized: 'scan.how.notRecognized',
  nothingFound: 'scan.how.nothingFound',
  searchEmpty: 'scan.how.searchEmpty',
};

/** Failures another photo would fix; for every other one, the same
 *  attempt is worth repeating as it was. */
const NEEDS_ANOTHER_PHOTO = ['vision_unreadable', 'image_too_large', 'unsupported_media_type'];

/** Never a dead end: what happened, once, and the ways forward. */
export function HowToFind({ item }: ItemProps<HowData>) {
  const app = useApp();
  const { scanId, reason, evidence, fromPhoto, failure } = item.data;
  const [typing, setTyping] = useState(false);
  const [text, setText] = useState('');
  const sameAgain = Boolean(failure) && !NEEDS_ANOTHER_PHOTO.includes(failure ?? '') && canRetry();
  const nothingRead = !failure && fromPhoto === true && readValues(evidence).length === 0;

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const value = text.trim();
    if (value) void searchByName(value, app);
  };
  const startTyping = () => {
    setText(nameFromReading(evidence)); // starts from what was read; editable
    setTyping(true);
  };
  const otherPhoto = () => app.commands.run(OPEN_CAMERA, { retry: true });

  return (
    <Card tone={failure ? 'warn' : 'plain'}>
      <p className="font-semibold" role={failure ? 'alert' : undefined}>
        {t(failure ? errorText(failure) : TITLE[reason])}
      </p>
      {nothingRead ? <p className="mt-1 text-sm text-muted">{t('scan.read.nothing')}</p> : null}
      {fromPhoto ? (
        <div className="mt-2">
          <ReadValues evidence={evidence} />
        </div>
      ) : null}
      <div className="mt-3 flex flex-col gap-2">
        {sameAgain ? (
          <Button variant="primary" full onClick={() => void retryLast(app)}>
            {t('scan.how.retry')}
          </Button>
        ) : null}
        <Button variant={sameAgain ? 'secondary' : 'primary'} full onClick={otherPhoto}>
          {t('scan.how.photo')}
        </Button>
        <p className="text-sm text-muted">{t('scan.how.photoHint')}</p>
        {typing ? (
          <form onSubmit={submit} className="flex gap-2">
            <input
              autoFocus
              value={text}
              onChange={(event) => setText(event.target.value)}
              placeholder={t('scan.how.searchPlaceholder')}
              aria-label={t('scan.how.searchPlaceholder')}
              enterKeyHint="search"
              className="min-h-touch min-w-0 flex-1 rounded-card border border-line bg-bg px-3 text-base text-text placeholder:text-faint"
            />
            <Button type="submit" variant="primary" disabled={!text.trim()}>
              {t('scan.how.search')}
            </Button>
          </form>
        ) : (
          <Button full onClick={startTyping}>
            {t('scan.how.type')}
          </Button>
        )}
        <Button full onClick={() => void leaveForLater(app, scanId)}>
          {t('scan.how.later')}
        </Button>
      </div>
    </Card>
  );
}
