import type { ReactNode } from 'react';

interface Props {
  href: string;
  label: string;
  children: ReactNode;
}

/** A square link out of the app, for rows where a text link would not
 *  fit. `href` is always an address the server sent. */
export function IconLink({ href, label, children }: Props) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      aria-label={label}
      className="inline-flex min-h-touch min-w-touch shrink-0 items-center justify-center rounded-full text-link"
    >
      {children}
    </a>
  );
}
