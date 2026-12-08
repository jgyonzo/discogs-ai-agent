import { useEffect, useRef, type ComponentType } from 'react';
import { useSections, useThreadState } from '../platform/app-context';
import { t } from '../platform/i18n/es';
import type { ItemProps, ThreadItem } from '../platform/model';

interface Props {
  platformItems?: ThreadItem[];
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  platformItemRenderers?: Record<string, ComponentType<ItemProps<any>>>;
  notices?: ComponentType[];
}

function Greeting() {
  const sections = useSections();
  return (
    <div className="px-1 py-6">
      <p className="text-xl font-semibold">{t('thread.greeting.title')}</p>
      <p className="mt-1 text-muted">{t('thread.greeting.body')}</p>
      {sections.map((section) =>
        section.greeting ? <section.greeting key={section.id} /> : null,
      )}
    </div>
  );
}

/** How close to the end still counts as "reading the latest". */
const NEAR_END = 80;

export function keepBottomOnResize(el: HTMLElement | null): () => void {
  if (!el || typeof ResizeObserver === 'undefined') return () => {};
  let atEnd = true;
  const onScroll = () => {
    atEnd = el.scrollHeight - el.scrollTop - el.clientHeight < NEAR_END;
  };
  // a resize does not fire `scroll`, so `atEnd` still says where the
  // person was BEFORE the area changed
  const observer = new ResizeObserver(() => {
    if (atEnd) el.scrollTop = el.scrollHeight;
  });
  el.addEventListener('scroll', onScroll, { passive: true });
  observer.observe(el);
  return () => {
    el.removeEventListener('scroll', onScroll);
    observer.disconnect();
  };
}

export function Thread({ platformItems = [], platformItemRenderers = {}, notices = [] }: Props) {
  const state = useThreadState();
  const sections = useSections();
  const end = useRef<HTMLDivElement>(null);
  const items = [...platformItems, ...state.items];

  // keep the newest content in view
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: 'end' });
  }, [items.length, state.items]);

  // when the visible area shrinks (the keyboard opens, the message field
  // grows) what was at the bottom stays at the bottom
  const box = useRef<HTMLElement>(null);
  useEffect(() => keepBottomOnResize(box.current), []);

  const renderers: Record<string, ComponentType<ItemProps<unknown>>> = { ...platformItemRenderers };
  for (const section of sections) Object.assign(renderers, section.itemRenderers);

  return (
    <main ref={box} className="min-h-0 flex-1 overflow-y-auto px-3" aria-live="polite">
      {items.length === 0 ? <Greeting /> : null}
      <ol className="flex flex-col gap-3 py-3">
        {items.map((item, index) => {
          const Renderer = renderers[item.kind];
          if (!Renderer) return null; // its section is not enabled
          return (
            <li key={item.id} data-kind={item.kind}>
              <Renderer item={item} last={index === items.length - 1} />
            </li>
          );
        })}
      </ol>
      {notices.map((Notice, index) => (
        <Notice key={index} />
      ))}
      <div ref={end} />
    </main>
  );
}
