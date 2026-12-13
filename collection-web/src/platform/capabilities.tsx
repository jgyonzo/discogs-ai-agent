// Who the user is and which sections they have: asked once, retryable.
import { useCallback, useEffect, useState } from 'react';
import { api } from './api/client';
import type { Me } from './api/types';

export type MeState =
  | { phase: 'loading' }
  | { phase: 'unreachable' }
  | { phase: 'ready'; me: Me };

export function useMe(): [MeState, () => void] {
  const [state, setState] = useState<MeState>({ phase: 'loading' });
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    let alive = true;
    setState({ phase: 'loading' });
    api
      .get<Me>('/api/platform/v1/me')
      .then((me) => alive && setState({ phase: 'ready', me }))
      .catch(() => alive && setState({ phase: 'unreachable' }));
    return () => {
      alive = false;
    };
  }, [attempt]);

  const retry = useCallback(() => setAttempt((n) => n + 1), []);
  return [state, retry];
}
