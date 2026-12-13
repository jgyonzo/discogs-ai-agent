import { useState, type FormEvent } from 'react';
import { useApp } from '../../platform/app-context';
import { t, type TextKey } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card } from '../../platform/ui';
import { OPEN_CAMERA, leaveForLater, searchByName } from './actions';
import type { HowData, HowReason } from './model';

const TITLE: Record<HowReason, TextKey> = {
  notThis: 'scan.how.notThis',
  notRecognized: 'scan.how.notRecognized',
  nothingFound: 'scan.how.nothingFound',
  searchEmpty: 'scan.how.searchEmpty',
};

/** Never a dead end: three ways forward. */
export function HowToFind({ item }: ItemProps<HowData>) {
  const app = useApp();
  const [typing, setTyping] = useState(false);
  const [text, setText] = useState('');

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const value = text.trim();
    if (value) void searchByName(value, app);
  };

  return (
    <Card>
      <p className="font-semibold">{t(TITLE[item.data.reason])}</p>
      <div className="mt-3 flex flex-col gap-2">
        <Button variant="primary" full onClick={() => app.commands.run(OPEN_CAMERA, { retry: true })}>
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
          <Button full onClick={() => setTyping(true)}>
            {t('scan.how.type')}
          </Button>
        )}
        <Button full onClick={() => void leaveForLater(app, item.data.scanId)}>
          {t('scan.how.later')}
        </Button>
      </div>
    </Card>
  );
}
