import type { ReactNode } from 'react';

interface Props {
  children: ReactNode;
  tone?: 'plain' | 'warn';
  label?: string;
}

export function Card({ children, tone = 'plain', label }: Props) {
  const border = tone === 'warn' ? 'border-warn' : 'border-line';
  return (
    <section aria-label={label} className={`rounded-card border ${border} bg-surface p-3`}>
      {children}
    </section>
  );
}
