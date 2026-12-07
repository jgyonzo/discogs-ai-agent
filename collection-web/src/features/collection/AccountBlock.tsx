import { useEffect, useState } from 'react';
import { useApp, useStatus } from '../../platform/app-context';
import { errorText } from '../../platform/api/errors';
import { t } from '../../platform/i18n/es';
import { Button, Card, LinkButton } from '../../platform/ui';
import { startSync } from './actions';
import { collectionApi } from './api';
import { headerText } from './headerText';

/** The collection's corner of the Account screen. */
export function AccountBlock() {
  const app = useApp();
  const status = useStatus();
  const [url, setUrl] = useState<string | null>(null);
  const [folder, setFolder] = useState<string | null | undefined>(undefined);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    collectionApi
      .status()
      .then((result) => alive && setUrl(result.collection_url))
      .catch(() => undefined);
    collectionApi
      .folders()
      .then((result) => {
        const target = (result.folders ?? []).find((f) => f.is_scan_target);
        if (!alive) return;
        if (!target) setFolder(null);
        else setFolder(target.folder_id === 1 ? t('folders.uncategorized') : target.name);
      })
      .catch(() => alive && setFolder(null));
    return () => {
      alive = false;
    };
  }, []);

  const running = status?.sync.state === 'running';
  const user = app.me.user.discogs_username ?? app.me.user.display_name;

  return (
    <Card label={t('coll.account.heading')}>
      <h3 className="font-semibold">{t('coll.account.heading')}</h3>
      <p className="mt-1 text-muted">{t('coll.account.connected', { user })}</p>
      {status ? <p className="mt-1">{headerText(status).text}</p> : null}
      {error ? (
        <p role="alert" className="mt-1 text-sm text-danger">
          {t(errorText(error))}
        </p>
      ) : null}
      <div className="mt-3">
        <Button
          variant="primary"
          full
          disabled={running}
          onClick={() => void startSync(app).then(setError)}
        >
          {t('coll.sync')}
        </Button>
      </div>
      <dl className="mt-4">
        <dt className="text-sm text-muted">{t('coll.account.scanFolder')}</dt>
        <dd>{folder === undefined ? t('app.loading') : (folder ?? t('coll.account.scanFolderUnknown'))}</dd>
      </dl>
      {url ? (
        <div className="mt-3">
          <LinkButton href={url}>{t('coll.account.open')}</LinkButton>
        </div>
      ) : null}
    </Card>
  );
}
