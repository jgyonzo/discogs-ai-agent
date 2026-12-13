import type { ReactNode } from 'react';

type Variant = 'primary' | 'secondary' | 'ghost' | 'chip';

const LOOK: Record<Variant, string> = {
  primary: 'bg-accent text-onAccent font-semibold',
  secondary: 'bg-raised text-text border border-line',
  ghost: 'bg-transparent text-muted underline underline-offset-4',
  chip: 'bg-surface text-text border border-line rounded-pill text-sm',
};

interface Props {
  children: ReactNode;
  onClick?: () => void;
  variant?: Variant;
  disabled?: boolean;
  full?: boolean;
  type?: 'button' | 'submit';
}

/** Every tappable action in the app is one of these: min 44×44 px. */
export function Button({
  children,
  onClick,
  variant = 'secondary',
  disabled = false,
  full = false,
  type = 'button',
}: Props) {
  return (
    <button
      type={type}
      onClick={onClick}
      disabled={disabled}
      className={`min-h-touch min-w-touch rounded-card px-4 py-2 text-center leading-tight disabled:opacity-50 ${LOOK[variant]} ${full ? 'w-full' : ''}`}
    >
      {children}
    </button>
  );
}
