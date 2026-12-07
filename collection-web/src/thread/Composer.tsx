import { useState, type FormEvent } from 'react';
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

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const value = text.trim();
    if (!value) return;
    setText('');
    if (contribution?.mode === 'search') contribution.submit(value, app);
    else texting?.submitText?.(value, app);
  };

  return (
    <form data-composer={searching ? 'search' : 'text'} onSubmit={submit} className={BAR}>
      {sections.flatMap((section) =>
        (section.composerActions ?? []).map((Action, index) => (
          <Action key={`${section.id}-${index}`} />
        )),
      )}
      {canType ? (
        <>
          <input
            value={text}
            onChange={(event) => setText(event.target.value)}
            placeholder={t(searching ? 'composer.search' : 'composer.placeholder')}
            aria-label={t(searching ? 'composer.search' : 'composer.placeholder')}
            enterKeyHint={searching ? 'search' : 'send'}
            autoComplete="off"
            className="min-h-touch min-w-0 flex-1 rounded-pill border border-line bg-surface px-4 text-base text-text placeholder:text-faint"
          />
          <IconButton label={t('composer.send')} type="submit" disabled={!text.trim()}>
            <SendIcon />
          </IconButton>
        </>
      ) : null}
    </form>
  );
}

const BAR =
  'flex items-center gap-2 border-t border-line bg-bg px-3 py-2 pb-[max(0.5rem,env(safe-area-inset-bottom))]';
