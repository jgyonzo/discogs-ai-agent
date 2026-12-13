import type { ReactNode } from 'react';

interface Props {
  children: ReactNode;
  /** Opens in a new tab; the address always comes from the server. */
  href?: string;
  onClick?: () => void;
  selected?: boolean;
  label?: string;
}

const BASE =
  'flex min-h-touch w-full items-center gap-3 rounded-card px-2 py-2 text-left text-text';

/** A whole-row tap target: a link when it has an address, else a button. */
export function Row({ children, href, onClick, selected = false, label }: Props) {
  const look = `${BASE} ${selected ? 'ring-2 ring-accent bg-raised' : ''}`;
  if (href) {
    return (
      <a href={href} target="_blank" rel="noopener noreferrer" aria-label={label} className={look}>
        {children}
      </a>
    );
  }
  if (onClick) {
    return (
      <button type="button" onClick={onClick} aria-pressed={selected} aria-label={label} className={look}>
        {children}
      </button>
    );
  }
  return <div className={look}>{children}</div>;
}
