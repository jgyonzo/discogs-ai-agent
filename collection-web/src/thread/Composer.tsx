import { useLayoutEffect, useRef, useState, type FormEvent, type KeyboardEvent } from 'react';
import { useApp, useSections, useThreadState } from '../platform/app-context';
import { t } from '../platform/i18n/es';
import { IconButton, SendIcon } from '../platform/ui';
import { composerOf } from './reducer';

/** The bottom bar. Its shape follows the composer-mode rules; what each
 *  mode does belongs to the section that asked for it. */
export function Composer() {
  const app = useApp();
  const state = useThreadState();
  const sections = useSections();
  const [text, setText] = useState('');
  const field = useRef<HTMLTextAreaElement>(null);

  // the field grows with what is written, up to a few lines, then scrolls
  useLayoutEffect(() => {
    const el = field.current;
    if (!el) return;
    el.style.height = 'auto';
    el.style.height = `${Math.min(el.scrollHeight, MAX_FIELD_HEIGHT)}px`;
  }, [text]);
  const contribution = composerOf(state, sections);

  if (contribution?.mode === 'session') {
    // no text field at all: scanning and chatting do not mix in a session
    return (
      <div data-composer="session" className={BAR}>
        <contribution.Component />
      </div>
    );
  }

  const searching = contribution?.mode === 'search';
  const texting = sections.find((section) => section.submitText);
  const canType = searching || Boolean(texting);

  const submit = (event?: FormEvent) => {
    event?.preventDefault();
    const value = text.trim();
    if (!value) return;
    setText('');
    if (contribution?.mode === 'search') contribution.submit(value, app);
    else texting?.submitText?.(value, app);
  };

  // with a keyboard, Enter sends and Shift+Enter breaks the line; on a
  // touch screen Enter breaks the line and the button sends, as in any
  // messaging app. A name search is one line either way.
  const onKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return;
    if (!searching && touchScreen()) return;
    event.preventDefault();
    submit();
  };

  return (
    <form data-composer={searching ? 'search' : 'text'} onSubmit={submit} className={BAR_GROWING}>
      {sections.flatMap((section) =>
        (section.composerActions ?? []).map((Action, index) => (
          <Action key={`${section.id}-${index}`} />
        )),
      )}
      {canType ? (
        <>
          <textarea
            ref={field}
            rows={1}
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={onKeyDown}
            placeholder={t(searching ? 'composer.search' : 'composer.placeholder')}
            aria-label={t(searching ? 'composer.search' : 'composer.placeholder')}
            enterKeyHint={searching ? 'search' : touchScreen() ? 'enter' : 'send'}
            autoComplete="off"
            className="min-h-touch min-w-0 flex-1 resize-none rounded-[22px] border border-line bg-surface px-4 py-[9px] text-base leading-6 text-text placeholder:text-faint"
          />
          <IconButton label={t('composer.send')} type="submit" disabled={!text.trim()}>
            <SendIcon />
          </IconButton>
        </>
      ) : null}
    </form>
  );
}

/** About five lines of text. */
const MAX_FIELD_HEIGHT = 140;

function touchScreen(): boolean {
  return typeof window.matchMedia === 'function' && window.matchMedia('(pointer: coarse)').matches;
}

const BAR =
  'flex items-center gap-2 border-t border-line bg-bg px-3 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom))]';

// the buttons stay level with the last line as the field grows
const BAR_GROWING = BAR.replace('items-center', 'items-end');
