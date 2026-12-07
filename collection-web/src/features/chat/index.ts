import type { SectionDefinition } from '../../platform/model';
import { AgentBubble, ChatError, ChatNote, ChatProgress, UserBubble } from './Bubble';
import { FolderPicker } from './FolderPicker';
import { MoveOffer } from './MoveOffer';
import { PlanCancelled, PlanCard, PlanResult } from './PlanCard';
import { Suggestions } from './Suggestions';
import { resumeChat, sendMessage } from './actions';
import { chatReducer } from './reducer';

const chat: SectionDefinition = {
  id: 'chat',
  capability: 'chat',
  reducer: chatReducer,
  itemRenderers: {
    user: UserBubble,
    agent: AgentBubble,
    chatProgress: ChatProgress,
    chatError: ChatError,
    chatNote: ChatNote,
    plan: PlanCard,
    planResult: PlanResult,
    planCancelled: PlanCancelled,
    moveOffer: MoveOffer,
  },
  submitText: (text, app) => void sendMessage(text, app),
  greeting: Suggestions,
  overlays: [FolderPicker],
  onResume: () => resumeChat(),
};

export default chat;
