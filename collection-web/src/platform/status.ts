// The collection status every section may read: one poller, shared.
// Polls every ~2 s only while a sync runs; otherwise on focus and on demand.
import { useSyncExternalStore } from 'react';
import { api } from './api/client';
import type { PlatformStatus } from './api/types';

export const RUNNING_POLL_MS = 2000;

export interface StatusStore {
  get(): PlatformStatus | null;
  subscribe(listener: () => void): () => void;
  refresh(): Promise<void>;
  start(): () => void;
}

export function createStatusStore(
  load: () => Promise<PlatformStatus> = () => api.get<PlatformStatus>('/api/platform/v1/status'),
): StatusStore {
  let current: PlatformStatus | null = null;
  let timer: ReturnType<typeof setTimeout> | null = null;
  let running = false;
  const listeners = new Set<() => void>();

  const schedule = () => {
    if (timer) clearTimeout(timer);
    timer = null;
    if (running && current?.sync.state === 'running') {
      timer = setTimeout(() => void refresh(), RUNNING_POLL_MS);
    }
  };

  async function refresh(): Promise<void> {
    try {
      const next = await load();
      if (JSON.stringify(next) !== JSON.stringify(current)) {
        current = next;
        listeners.forEach((listener) => listener());
      }
    } catch {
      // keep the last known status; the next refresh tries again
    }
    schedule();
  }

  return {
    get: () => current,
    subscribe(listener) {
      listeners.add(listener);
      return () => listeners.delete(listener);
    },
    refresh,
    start() {
      running = true;
      const onFocus = () => void refresh();
      const onVisible = () => {
        if (document.visibilityState === 'visible') void refresh();
      };
      window.addEventListener('focus', onFocus);
      document.addEventListener('visibilitychange', onVisible);
      void refresh();
      return () => {
        running = false;
        if (timer) clearTimeout(timer);
        window.removeEventListener('focus', onFocus);
        document.removeEventListener('visibilitychange', onVisible);
      };
    },
  };
}

export function useStatusOf(store: StatusStore): PlatformStatus | null {
  return useSyncExternalStore(store.subscribe, store.get, store.get);
}
