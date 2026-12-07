import { useApp, useThreadState } from '../../platform/app-context';
import { errorText } from '../../platform/api/errors';
import type { PlaylistBlock, RecordsBlock } from '../../platform/api/types';
import { t } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card } from '../../platform/ui';
import { retryMessage, sendMessage } from './actions';
import type { AgentData, ErrorData, NoteData, UserData } from './model';
import { PlaylistCard } from './PlaylistCard';
import { RecordRows } from './RecordRows';

export function UserBubble({ item }: ItemProps<UserData>) {
  const app = useApp();
  const failed = item.data.delivery === 'failed';
  return (
    <div className="flex flex-col items-end gap-1">
      <p
        data-delivery={item.data.delivery}
        className={`max-w-[85%] whitespace-pre-wrap rounded-[18px_18px_4px_18px] bg-raised px-4 py-2 ${failed ? 'opacity-50' : ''}`}
      >
        {item.data.text}
      </p>
      {failed ? (
        <div className="flex items-center gap-2">
          <span role="alert" className="text-sm text-danger">
            {t('chat.unsent')}
          </span>
          <Button variant="chip" onClick={() => void retryMessage(app, item.id)}>
            {t('chat.retry')}
          </Button>
        </div>
      ) : null}
    </div>
  );
}

/** The agent's words are shown as plain text — never as markup. */
export function AgentBubble({ item, last }: ItemProps<AgentData>) {
  const app = useApp();
  const state = useThreadState();
  const blocks = item.data.blocks ?? [];
  const records = blocks.find((b): b is RecordsBlock => b.type === 'records');
  const playlist = blocks.find((b): b is PlaylistBlock => b.type === 'playlist');
  const busy = state.items.some((i) => i.kind === 'chatProgress');
  // up to two ways to go on, only under the newest answer that listed records
  const followUps = last && records && !busy;
  return (
    <div>
      <p className="max-w-[92%] whitespace-pre-wrap rounded-[18px_18px_18px_4px] bg-surface px-4 py-2">
        {item.data.text}
      </p>
      {records ? <RecordRows block={records} /> : null}
      {playlist ? <PlaylistCard block={playlist} /> : null}
      {followUps ? (
        <div className="mt-2 flex flex-wrap gap-2">
          <Button variant="chip" onClick={() => void sendMessage(t('chat.follow.move'), app)}>
            {t('chat.follow.move')}
          </Button>
          <Button variant="chip" onClick={() => void sendMessage(t('chat.follow.playlist'), app)}>
            {t('chat.follow.playlist')}
          </Button>
        </div>
      ) : null}
    </div>
  );
}

export function ChatProgress() {
  return (
    <p role="status" className="px-1 text-muted">
      {t('chat.thinking')}
    </p>
  );
}

export function ChatError({ item }: ItemProps<ErrorData>) {
  return (
    <Card tone="warn">
      <p role="alert">{t(errorText(item.data.code))}</p>
    </Card>
  );
}

export function ChatNote({ item }: ItemProps<NoteData>) {
  return <p className="px-1 text-muted">{t(item.data.textKey)}</p>;
}
