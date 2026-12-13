import { useApp } from '../../platform/app-context';
import { t, type TextKey } from '../../platform/i18n/es';
import { Button } from '../../platform/ui';
import { sendMessage } from './actions';

const QUESTIONS: TextKey[] = [
  'chat.suggest.count',
  'chat.suggest.genres',
  'chat.suggest.rare',
  'chat.suggest.playlist',
];

// Offered by whichever section has it; this section only knows the name.
const OPEN_CAMERA = 'scan/openCamera';

/** Ways to start, on the empty thread. */
export function Suggestions() {
  const app = useApp();
  return (
    <div className="mt-4 flex flex-col items-start gap-2">
      {app.sections.includes('scan') ? (
        <Button variant="chip" onClick={() => app.commands.run(OPEN_CAMERA)}>
          {t('chat.suggest.scan')}
        </Button>
      ) : null}
      {QUESTIONS.map((key) => (
        <Button key={key} variant="chip" onClick={() => void sendMessage(t(key), app)}>
          {t(key)}
        </Button>
      ))}
    </div>
  );
}
