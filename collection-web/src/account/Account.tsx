import { useSections } from '../platform/app-context';
import { t } from '../platform/i18n/es';
import { BackIcon, Button, IconButton } from '../platform/ui';

interface Props {
  onClose: () => void;
}

/** Everything that is not conversation lives here, behind the avatar.
 *  What it shows is whatever the enabled sections contribute. */
export function Account({ onClose }: Props) {
  const sections = useSections();
  return (
    <div role="dialog" aria-modal="true" aria-label={t('account.title')} className="fixed inset-x-0 top-0 h-[var(--app-height,100dvh)] z-20 flex flex-col bg-bg">
      <header className="flex items-center gap-2 border-b border-line px-2 py-2 pt-[max(0.5rem,env(safe-area-inset-top))]">
        <IconButton label={t('account.back')} onClick={onClose}>
          <BackIcon />
        </IconButton>
        <h2 className="text-lg font-semibold">{t('account.title')}</h2>
      </header>
      <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-y-auto p-3">
        {sections.flatMap((section) =>
          (section.accountBlocks ?? []).map((Block, index) => (
            <Block key={`${section.id}-${index}`} />
          )),
        )}
        {/* opened from the home screen there is no browser bar to reload with */}
        <div className="mt-auto pt-3">
          <Button full onClick={() => window.location.reload()}>
            {t('account.reload')}
          </Button>
          <p className="mt-2 text-sm text-muted">{t('account.reloadHint')}</p>
        </div>
      </div>
    </div>
  );
}
