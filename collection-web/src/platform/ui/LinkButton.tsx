import type { ReactNode } from 'react';

interface Props {
  href: string;
  children: ReactNode;
  variant?: 'primary' | 'quiet';
  full?: boolean;
}

/** A link out of the app that looks like an action. Never built here:
 *  `href` is always an address the server sent. */
export function LinkButton({ href, children, variant = 'quiet', full = false }: Props) {
  const look =
    variant === 'primary'
      ? 'bg-accent text-onAccent font-semibold rounded-card px-4'
      : 'text-link underline underline-offset-4';
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className={`inline-flex min-h-touch min-w-touch items-center justify-center py-2 ${look} ${full ? 'w-full' : ''}`}
    >
      {children}
    </a>
  );
}
