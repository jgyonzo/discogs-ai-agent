import { useApp } from '../../platform/app-context';
import { errorText } from '../../platform/api/errors';
import type { MoveOutcome } from '../../platform/api/types';
import { discos, plural, t } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card } from '../../platform/ui';
import { cancelPlan, confirmPlan } from './actions';
import { isUncategorized, type PlanData, type PlanResultData } from './model';

const SHOWN = 6;

export function folderLabel(name: string): string {
  return isUncategorized(name) ? t('folders.uncategorized') : name;
}

/** Nothing moves until the button that names the action is tapped. */
export function PlanCard({ item }: ItemProps<PlanData>) {
  const app = useApp();
  const { plan, state, errorCode } = item.data;
  const count = discos(plan.move_count);
  const moves = plan.moves ?? [];
  const executing = state === 'executing';
  const hidden = moves.length - SHOWN;
  return (
    <Card>
      <p className="font-semibold">
        {t(plan.creates_folder ? 'plan.titleNew' : 'plan.title', {
          discos: count,
          folder: folderLabel(plan.target_folder_name),
        })}
      </p>
      <ul className="mt-2 text-sm text-muted">
        {moves.slice(0, SHOWN).map((move, index) => (
          <li key={index} className="truncate">
            {move}
          </li>
        ))}
        {hidden > 0 ? <li>{t('plan.more', { n: hidden })}</li> : null}
      </ul>
      <p className="mt-2 text-sm">{t(executing ? 'plan.moving' : 'plan.nothingYet')}</p>
      {errorCode ? (
        <p role="alert" className="mt-1 text-sm text-danger">
          {t(errorText(errorCode))}
        </p>
      ) : null}
      {executing ? null : (
        <div className="mt-3 flex gap-2">
          <div className="flex-1">
            <Button variant="primary" full onClick={() => void confirmPlan(app, item.id, item.data)}>
              {t('plan.confirm', { discos: count })}
            </Button>
          </div>
          <Button onClick={() => void cancelPlan(app, item.id, item.data)}>{t('plan.cancel')}</Button>
        </div>
      )}
    </Card>
  );
}

/** The app's own wording for a failed move — never the server's text. */
export function failureReason(move: MoveOutcome): string {
  return /no longer found/i.test(move.error ?? '') ? t('plan.failed.gone') : t('plan.failed.generic');
}

export function PlanResult({ item }: ItemProps<PlanResultData>) {
  const moves = item.data.moves ?? [];
  const ok = moves.filter((move) => move.result === 'ok').length;
  const folder = folderLabel(item.data.targetFolder);
  return (
    <Card>
      <p className="font-semibold">
        {ok === moves.length
          ? plural('plan.resultAll', ok, { folder })
          : t('plan.result', { ok, total: moves.length, folder })}
      </p>
      <ul className="mt-2 text-sm">
        {moves.map((move, index) => (
          <li key={index} className={move.result === 'ok' ? 'text-muted' : 'text-danger'}>
            {move.result === 'ok'
              ? move.display
              : `${move.display} — ${t('plan.failedMark')}: ${failureReason(move)}`}
          </li>
        ))}
      </ul>
    </Card>
  );
}

export function PlanCancelled() {
  return <p className="px-1 text-muted">{t('plan.cancelled')}</p>;
}
