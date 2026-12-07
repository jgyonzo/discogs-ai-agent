import { useApp } from '../../platform/app-context';
import { plural, t } from '../../platform/i18n/es';
import type { ItemProps } from '../../platform/model';
import { Button, Card } from '../../platform/ui';
import { openPicker } from './actions';
import type { OfferData } from './model';

/** After a scan session: offer to move what was added. Nothing is asked
 *  of Discogs until a plan is confirmed. */
export function MoveOffer({ item }: ItemProps<OfferData>) {
  const app = useApp();
  const { scanIds } = item.data;
  return (
    <Card>
      <p>{plural('offer.text', scanIds.length)}</p>
      <div className="mt-3 flex flex-col gap-2">
        <Button variant="primary" full onClick={() => void openPicker(app, item.id, scanIds)}>
          {t('offer.choose')}
        </Button>
        <Button full onClick={() => app.dispatch({ type: 'chat/offerDeclined', itemId: item.id })}>
          {t('offer.leave')}
        </Button>
      </div>
    </Card>
  );
}
