import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Account } from './account/Account';
import type { Me, SectionId } from './platform/api/types';
import { AppProvider } from './platform/app-context';
import { useMe } from './platform/capabilities';
import { createCommands } from './platform/commands';
import type { PlatformExtensions } from './platform/extensions';
import { t } from './platform/i18n/es';
import {
  STATUS_EVENT,
  type AppCtx,
  type SectionDefinition,
  type SectionLoader,
  type ThreadEvent,
  type ThreadState,
} from './platform/model';
import { useOverlay } from './platform/overlay';
import { loadSections } from './platform/registry';
import { Banner, Loading, ShellNotices, Unreachable } from './platform/shell';
import { createStatusStore, useStatusOf, type StatusStore } from './platform/status';
import { Composer } from './thread/Composer';
import { Header } from './thread/Header';
import { makeReducer } from './thread/reducer';
import { Thread } from './thread/Thread';

// Each section is its own lazily loaded part of the app.
export const SECTION_LOADERS: Partial<Record<SectionId, SectionLoader>> = {
  scan: () => import('./features/scan'),
  chat: () => import('./features/chat'),
  collection: () => import('./features/collection'),
};

interface Props {
  loaders?: Partial<Record<SectionId, SectionLoader>>;
  extensions?: PlatformExtensions;
  statusStore?: StatusStore;
}

export function App({ loaders = SECTION_LOADERS, extensions = {}, statusStore }: Props) {
  const [meState, retryMe] = useMe();
  if (meState.phase === 'loading') return <Loading />;
  if (meState.phase === 'unreachable') return <Unreachable onRetry={retryMe} />;
  const gate = extensions.gate?.(meState.me) ?? null;
  if (gate) return <>{gate}</>;
  return <Shell me={meState.me} loaders={loaders} extensions={extensions} statusStore={statusStore} />;
}

interface ShellProps extends Required<Pick<Props, 'loaders' | 'extensions'>> {
  me: Me;
  statusStore?: StatusStore;
}

function Shell({ me, loaders, extensions, statusStore }: ShellProps) {
  const [sections, setSections] = useState<SectionDefinition[] | null>(null);
  const [failed, setFailed] = useState<SectionId[]>([]);
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<ThreadState>({ items: [], slices: {} });
  const stateRef = useRef(state);
  const sectionsRef = useRef<SectionDefinition[]>([]);
  const store = useMemo(() => statusStore ?? createStatusStore(), [statusStore]);
  const status = useStatusOf(store);
  const commands = useMemo(() => createCommands(), []);
  const [accountOpen, openAccount, closeAccount] = useOverlay('account');

  const dispatch = useCallback((event: ThreadEvent) => {
    stateRef.current = makeReducer(sectionsRef.current)(stateRef.current, event);
    setState(stateRef.current);
  }, []);

  const app = useMemo<AppCtx>(
    () => ({
      getState: () => stateRef.current,
      dispatch,
      refreshStatus: () => void store.refresh(),
      commands,
      me,
      sections: (sections ?? []).map((section) => section.id),
    }),
    [dispatch, store, commands, me, sections],
  );

  // load the enabled sections, then rebuild the thread from the server
  useEffect(() => {
    let alive = true;
    void loadSections(me.sections ?? [], loaders).then(async (loaded) => {
      if (!alive) return;
      sectionsRef.current = loaded.definitions;
      setSections(loaded.definitions);
      setFailed(loaded.failed);
      const resumeCtx: AppCtx = {
        getState: () => stateRef.current,
        dispatch,
        refreshStatus: () => void store.refresh(),
        commands,
        me,
        sections: loaded.definitions.map((section) => section.id),
      };
      for (const section of loaded.definitions) {
        try {
          const events = (await section.onResume?.(resumeCtx)) ?? [];
          if (alive) events.forEach(dispatch);
        } catch {
          // the thread simply starts without that section's past
        }
      }
    });
    return () => {
      alive = false;
    };
  }, [me, loaders, attempt, dispatch, store, commands]);

  // the collection status: one poller, published to every section
  useEffect(() => store.start(), [store]);
  useEffect(() => {
    if (status && sections) dispatch({ type: STATUS_EVENT, status });
  }, [status, sections, dispatch]);

  if (!sections) return <Loading />;

  return (
    <AppProvider value={{ app, state, status, sections }}>
      <div className="mx-auto flex h-full max-w-xl flex-col bg-bg text-text">
        <Header onAccount={openAccount} indicator={extensions.avatarIndicator} />
        <ShellNotices />
        {failed.length > 0 ? (
          <Banner
            text={t('shell.sectionDown')}
            action={t('shell.retry')}
            onAction={() => setAttempt((n) => n + 1)}
          />
        ) : null}
        <Thread
          platformItems={extensions.platformItems}
          platformItemRenderers={extensions.platformItemRenderers}
        />
        <Composer />
        {sections.flatMap((section) =>
          (section.overlays ?? []).map((Overlay, index) => (
            <Overlay key={`${section.id}-${index}`} />
          )),
        )}
        {accountOpen ? <Account onClose={closeAccount} /> : null}
      </div>
    </AppProvider>
  );
}
