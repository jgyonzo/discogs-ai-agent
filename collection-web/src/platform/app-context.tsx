import { createContext, useContext } from 'react';
import type { PlatformStatus } from './api/types';
import type { AppCtx, SectionDefinition, ThreadState } from './model';

export interface AppValue {
  app: AppCtx;
  state: ThreadState;
  status: PlatformStatus | null;
  sections: SectionDefinition[];
}

const Context = createContext<AppValue | null>(null);
export const AppProvider = Context.Provider;

function useValue(): AppValue {
  const value = useContext(Context);
  if (!value) throw new Error('outside the app');
  return value;
}

/** Stable handle for actions: dispatch, state getter, commands. */
export function useApp(): AppCtx {
  return useValue().app;
}

export function useThreadState(): ThreadState {
  return useValue().state;
}

export function useStatus(): PlatformStatus | null {
  return useValue().status;
}

export function useSections(): SectionDefinition[] {
  return useValue().sections;
}
