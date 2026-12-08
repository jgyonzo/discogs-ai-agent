import type { SectionDefinition } from '../../platform/model';
import { AccountBlock } from './AccountBlock';
import { HeaderStatus } from './HeaderStatus';
import { SyncLine } from './SyncLine';
import { collectionReducer } from './reducer';

const collection: SectionDefinition = {
  id: 'collection',
  capability: 'collection',
  reducer: collectionReducer,
  itemRenderers: { statusLine: SyncLine },
  headerStatus: HeaderStatus,
  accountBlocks: [AccountBlock],
};

export default collection;
