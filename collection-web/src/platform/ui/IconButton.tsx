import type { ReactNode } from 'react';

interface Props {
  /** What the button does — read by screen readers. */
  label: string;
  onClick?: () => void;
  children: ReactNode;
  variant?: 'plain' | 'accent';
  disabled?: boolean;
  type?: 'button' | 'submit';
}

export function IconButton({
  label,
  onClick,
  children,
  variant = 'plain',
  disabled = false,
  type = 'button',
}: Props) {
  const look = variant === 'accent' ? 'bg-accent text-onAccent' : 'bg-raised text-text';
  return (
    <button
      type={type}
      aria-label={label}
      title={label}
      onClick={onClick}
      disabled={disabled}
      className={`relative inline-flex h-11 min-h-touch w-11 min-w-touch shrink-0 items-center justify-center rounded-full disabled:opacity-50 ${look}`}
    >
      {children}
    </button>
  );
}
