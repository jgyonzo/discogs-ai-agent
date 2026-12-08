import { useApp } from '../../platform/app-context';
import { errorText } from '../../platform/api/errors';
import { t } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card } from '../../platform/ui';
import { startSync } from './actions';
import type { LineData } from './reducer';

export function SyncLine({ item }: ItemProps<LineData>) {
  const app = useApp();
  const { what, done, total, errorCode } = item.data;
  let text: string;
  let action: string;
  if (what === 'missing') {
    text = t('coll.line.missing');
    action = t('coll.sync');
  } else if (what === 'syncChanged') {
    text = t('coll.line.changed');
    action = t('coll.syncAgain');
  } else {
    const counted = done != null && total != null && total > 0;
    // it went through every record and still is not complete (one could
    // not be read, or the collection changed meanwhile): nothing was "cut"
    if (counted && done >= total) text = t('coll.line.unfinished');
    else if (counted) text = t('coll.line.interrupted', { done, total });
    else text = t('coll.line.interruptedNoCount');
    action = t('coll.resume');
  }
  return (
    <Card tone="warn">
      <p>{text}</p>
      {errorCode ? (
        <p role="alert" className="mt-1 text-sm text-danger">
          {t(errorText(errorCode))}
        </p>
      ) : null}
      <div className="mt-2">
        <Button variant="primary" onClick={() => void startSync(app)}>
          {action}
        </Button>
      </div>
    </Card>
  );
}
