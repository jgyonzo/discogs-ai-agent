import { useEffect, useState, type ReactNode } from 'react';
import { t } from './i18n/es';
import { registerWorker, type Reload } from './pwa';
import { Button } from './ui';

/** Full-screen message when the server cannot be reached. Shows nothing
 *  of the collection: there is no data on the device to show. */
export function Unreachable({ onRetry }: { onRetry: () => void }) {
  return (
    <div role="alert" className="flex h-full flex-col items-center justify-center gap-3 p-6 text-center">
      <p className="text-lg font-semibold">{t('shell.offline.title')}</p>
      <p className="text-muted">{t('shell.offline.body')}</p>
      <Button variant="primary" onClick={onRetry}>
        {t('shell.retry')}
      </Button>
    </div>
  );
}

export function Loading() {
  return (
    <div role="status" className="flex h-full items-center justify-center text-muted">
      {t('app.loading')}
    </div>
  );
}

export function Banner({ text, action, onAction }: { text: string; action: string; onAction: () => void }) {
  return (
    <div role="status" className="flex items-center justify-between gap-2 bg-raised px-3 py-1 text-sm">
      <span>{text}</span>
      <Button variant="chip" onClick={onAction}>
        {action}
      </Button>
    </div>
  );
}

/** "There is a new version" and "reload to update" notices. */
export function ShellNotices({ register = registerWorker }: { register?: typeof registerWorker }) {
  const [reload, setReload] = useState<Reload | null>(null);
  const [stale, setStale] = useState(false);

  useEffect(() => {
    void register((apply) => setReload(() => apply));
    // a part of the app that no longer exists on the server (new version)
    const onChunk = (event: Event) => {
      event.preventDefault();
      setStale(true);
    };
    window.addEventListener('vite:preloadError', onChunk);
    return () => window.removeEventListener('vite:preloadError', onChunk);
  }, [register]);

  const notices: ReactNode[] = [];
  if (reload) {
    notices.push(<Banner key="update" text={t('shell.update')} action={t('shell.reload')} onAction={reload} />);
  } else if (stale) {
    notices.push(
      <Banner key="stale" text={t('shell.chunk')} action={t('shell.reload')} onAction={() => window.location.reload()} />,
    );
  }
  return <>{notices}</>;
}
