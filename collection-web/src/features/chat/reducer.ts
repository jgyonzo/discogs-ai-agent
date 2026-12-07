import type { Block, FolderView, HistoryEntry, MoveOutcome, PendingPlan } from '../../platform/api/types';
import {
  append,
  patchItem,
  replaceItem,
  slice,
  orderByTime,
  withSlice,
  type ThreadEvent,
  type ThreadItem,
  type ThreadState,
} from '../../platform/model';
import {
  CHAT,
  INITIAL,
  type AgentData,
  type ChatSlice,
  type OfferData,
  type Picker,
  type PlanData,
  type PlanResultData,
  type UserData,
} from './model';

const item = <K extends string, D>(id: string, kind: K, data: D): ThreadItem<K, D> => ({
  id,
  kind,
  section: CHAT,
  data,
});

export function chatSlice(state: ThreadState): ChatSlice {
  return slice(state, CHAT, INITIAL);
}

export function pendingPlan(state: ThreadState): ThreadItem<'plan', PlanData> | null {
  return (state.items.find((i) => i.kind === 'plan') as ThreadItem<'plan', PlanData> | undefined) ?? null;
}

/** There is one pending plan at most: an earlier one stops being valid. */
function voidPlans(state: ThreadState): ThreadState {
  return {
    ...state,
    items: state.items.map((i) =>
      i.kind === 'plan' ? item(`${i.id}-cancelled`, 'planCancelled', {}) : i,
    ),
  };
}

function dropProgress(state: ThreadState): ThreadState {
  return { ...state, items: state.items.filter((i) => i.kind !== 'chatProgress') };
}

function withPlan(state: ThreadState, plan: PendingPlan | null | undefined): ThreadState {
  if (!plan) return state;
  const data: PlanData = { plan, state: 'proposed', errorCode: null };
  return append(voidPlans(state), item(`plan-${plan.plan_id}`, 'plan', data));
}

function setPicker(state: ThreadState, picker: Picker | null): ThreadState {
  return withSlice(state, CHAT, { ...chatSlice(state), picker });
}

function fromHistory(entry: HistoryEntry, index: number): ThreadItem {
  const at = entry.at ? Date.parse(entry.at) : NaN;
  const built = historyItem(entry, `history-${index}`);
  return Number.isNaN(at) ? built : { ...built, at };
}

function historyItem(entry: HistoryEntry, id: string): ThreadItem {
  switch (entry.kind) {
    case 'user':
      return item<'user', UserData>(id, 'user', { text: entry.text, delivery: 'sent' });
    case 'assistant':
      return item<'agent', AgentData>(id, 'agent', {
        text: entry.text,
        blocks: (entry.blocks ?? []) as Block[],
      });
    case 'plan_result':
      return item<'planResult', PlanResultData>(id, 'planResult', {
        targetFolder: entry.plan_result?.target_folder ?? '',
        moves: entry.moves ?? [],
      });
    case 'plan_cancelled':
      return item(id, 'planCancelled', {});
    default:
      return item(id, 'chatError', { code: 'chat_error' });
  }
}

function reduce(state: ThreadState, event: ThreadEvent): ThreadState {
  switch (event.type) {
    case 'chat/send': {
      // a new message voids a plan that was waiting (the server does too)
      const user: UserData = { text: event.text as string, delivery: 'sending' };
      return append(
        voidPlans(state),
        item(event.id as string, 'user', user),
        item(event.progressId as string, 'chatProgress', { what: 'thinking' }),
      );
    }

    case 'chat/retry': {
      const next = patchItem<UserData>(state, event.id as string, { delivery: 'sending' });
      return append(next, item(event.progressId as string, 'chatProgress', { what: 'thinking' }));
    }

    case 'chat/reply': {
      let next = patchItem<UserData>(dropProgress(state), event.id as string, { delivery: 'sent' });
      const agent: AgentData = { text: event.reply as string, blocks: event.blocks as Block[] };
      next = append(next, item(`reply-${event.id as string}`, 'agent', agent));
      return withPlan(next, event.plan as PendingPlan | null);
    }

    case 'chat/unsent':
      return patchItem<UserData>(dropProgress(state), event.id as string, { delivery: 'failed' });

    case 'chat/failed': {
      const next = patchItem<UserData>(dropProgress(state), event.id as string, { delivery: 'sent' });
      return append(next, item(`error-${event.id as string}-${next.items.length}`, 'chatError', {
        code: event.code as string,
      }));
    }

    case 'chat/history': {
      const entries = event.entries as HistoryEntry[];
      // interleaved by time with whatever other sections already rebuilt
      const next = { ...state, items: orderByTime([...entries.map(fromHistory), ...state.items]) };
      return withPlan(next, event.pendingPlan as PendingPlan | null);
    }

    case 'chat/planExecuting':
      return patchItem<PlanData>(state, event.itemId as string, { state: 'executing', errorCode: null });

    case 'chat/planError':
      return patchItem<PlanData>(state, event.itemId as string, {
        state: 'proposed',
        errorCode: event.code as string,
      });

    case 'chat/planGone':
      return replaceItem(state, event.itemId as string, [
        item(`${event.itemId as string}-gone`, 'chatError', { code: 'no_pending_plan' }),
      ]);

    case 'chat/planResult': {
      const data: PlanResultData = {
        targetFolder: event.targetFolder as string,
        moves: event.moves as MoveOutcome[],
      };
      return replaceItem(state, event.itemId as string, item(`${event.itemId as string}-result`, 'planResult', data));
    }

    case 'chat/planCancelled':
      return replaceItem(
        state,
        event.itemId as string,
        item(`${event.itemId as string}-cancelled`, 'planCancelled', {}),
      );

    // another section finished a scan session: offer to move what it added
    case 'scan/sessionFinished': {
      const scanIds = (event.scanIds as string[]) ?? [];
      if (scanIds.length === 0) return state;
      const offer: OfferData = { scanIds };
      return append(state, item(`offer-${scanIds[0]}-${state.items.length}`, 'moveOffer', offer));
    }

    case 'chat/offerDeclined':
      return setPicker(
        replaceItem(state, event.itemId as string, item(`${event.itemId as string}-left`, 'chatNote', { textKey: 'offer.left' })),
        null,
      );

    case 'chat/pickerOpen':
      return setPicker(state, {
        offerId: event.itemId as string,
        scanIds: event.scanIds as string[],
        status: 'loading',
        folders: [],
        errorCode: null,
      });

    case 'chat/pickerFolders': {
      const picker = chatSlice(state).picker;
      return picker
        ? setPicker(state, { ...picker, status: 'ready', folders: event.folders as FolderView[] })
        : state;
    }

    case 'chat/pickerWorking': {
      const picker = chatSlice(state).picker;
      return picker ? setPicker(state, { ...picker, status: 'working', errorCode: null }) : state;
    }

    case 'chat/pickerError': {
      const picker = chatSlice(state).picker;
      return picker
        ? setPicker(state, { ...picker, status: 'ready', errorCode: event.code as string })
        : state;
    }

    case 'chat/pickerClose':
      return setPicker(state, null);

    case 'chat/planFromScans': {
      const picker = chatSlice(state).picker;
      let next = setPicker(state, null);
      if (picker) next = replaceItem(next, picker.offerId, null);
      return withPlan(next, event.plan as PendingPlan);
    }

    default:
      return state;
  }
}

export function chatReducer(state: ThreadState, event: ThreadEvent): ThreadState {
  return event.type.startsWith('chat/') || event.type === 'scan/sessionFinished'
    ? reduce(state, event)
    : state;
}
