// A layer over the thread that the phone's "back" gesture closes.
import { useCallback, useEffect, useState } from 'react';

export function useOverlay(name: string): [boolean, () => void, () => void] {
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (!open) return;
    const onPop = () => setOpen(false);
    window.addEventListener('popstate', onPop);
    return () => window.removeEventListener('popstate', onPop);
  }, [open]);

  const show = useCallback(() => {
    window.history.pushState({ overlay: name }, '');
    setOpen(true);
  }, [name]);

  const hide = useCallback(() => {
    setOpen(false);
    if ((window.history.state as { overlay?: string } | null)?.overlay === name) {
      window.history.back();
    }
  }, [name]);

  return [open, show, hide];
}
