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

export function Thread({ platformItems = [], platformItemRenderers = {}, notices = [] }: Props) {
  const state = useThreadState();
  const sections = useSections();
  const end = useRef<HTMLDivElement>(null);
  const items = [...platformItems, ...state.items];

  // keep the newest content in view
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: 'end' });
  }, [items.length, state.items]);

  const renderers: Record<string, ComponentType<ItemProps<unknown>>> = { ...platformItemRenderers };
  for (const section of sections) Object.assign(renderers, section.itemRenderers);

  return (
    <main className="min-h-0 flex-1 overflow-y-auto px-3" aria-live="polite">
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
