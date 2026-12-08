import type { ReactNode } from 'react';
import { useSections } from '../platform/app-context';
import { t } from '../platform/i18n/es';
import { IconButton, PersonIcon } from '../platform/ui';

interface Props {
  onAccount: () => void;
  indicator?: ReactNode;
}

export function Header({ onAccount, indicator }: Props) {
  const sections = useSections();
  return (
    <header className="flex items-center gap-3 border-b border-line bg-bg px-4 py-2 pt-[max(0.5rem,env(safe-area-inset-top))]">
      <div className="min-w-0 flex-1">
        <h1 className="truncate text-base font-semibold">{t('app.title')}</h1>
        {sections.map((section) =>
          section.headerStatus ? <section.headerStatus key={section.id} /> : null,
        )}
      </div>
      <IconButton label={t('header.account')} onClick={onAccount}>
        <PersonIcon />
        {indicator ? (
          <span data-testid="avatar-indicator" className="absolute right-0 top-0">
            {indicator}
          </span>
        ) : null}
      </IconButton>
    </header>
  );
}
