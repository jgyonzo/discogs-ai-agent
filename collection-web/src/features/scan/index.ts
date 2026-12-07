import type { SectionDefinition } from '../../platform/model';
import { CameraAction, CameraInput } from './CameraAction';
import { EditionsSheet } from './EditionsSheet';
import { HowToFind } from './HowToFind';
import { MatchCard } from './MatchCard';
import { SessionCard, SessionComposer } from './SessionCard';
import { resumeScan, searchByName } from './actions';
import { PhotoItem, ScanError, ScanNote, ScanProgress } from './items';
import { openSession, scanReducer, unresolved } from './reducer';

const scan: SectionDefinition = {
  id: 'scan',
  capability: 'scan',
  reducer: scanReducer,
  itemRenderers: {
    photo: PhotoItem,
    scanProgress: ScanProgress,
    match: MatchCard,
    howToFind: HowToFind,
    session: SessionCard,
    scanError: ScanError,
    scanNote: ScanNote,
  },
  composerActions: [CameraAction],
  composer: (state) => {
    if (openSession(state)) return { mode: 'session', Component: SessionComposer };
    if (unresolved(state)) return { mode: 'search', submit: (text, app) => void searchByName(text, app) };
    return null;
  },
  overlays: [CameraInput, EditionsSheet],
  onResume: () => resumeScan(),
};

export default scan;
