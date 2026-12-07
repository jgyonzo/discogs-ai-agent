import { useStatus } from '../../platform/app-context';
import { headerText, type Dot } from './headerText';

const DOT: Record<Dot, string> = {
  ok: 'bg-ok',
  warn: 'bg-warn',
  busy: 'bg-link animate-pulse',
  none: 'bg-faint',
};

export function HeaderStatus() {
  const status = useStatus();
  if (!status) return null;
  const { text, dot } = headerText(status);
  return (
    <p data-testid="collection-status" className="flex items-center gap-2 truncate text-sm text-muted">
      <span data-dot={dot} className={`inline-block h-2 w-2 shrink-0 rounded-full ${DOT[dot]}`} />
      <span className="truncate">{text}</span>
    </p>
  );
}
