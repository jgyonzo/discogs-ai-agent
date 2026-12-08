// What the thread and every section agree on. Sections import this (and
// only `platform/`); they never import each other or the thread.
import type { ComponentType } from 'react';
import type { Me, PlatformStatus, SectionId } from './api/types';

export interface ThreadItem<K extends string = string, D = unknown> {
  id: string;
  kind: K;
  /** Which section placed it ('platform' for the shell's own). */
  section: SectionId | 'platform';
  data: D;
  /** When it happened (ms), where the server says so. */
  at?: number;
}

/** Chronological order for a thread rebuilt from several sources. An item
 *  without a time stays right after the one before it. */
export function orderByTime(items: ThreadItem[]): ThreadItem[] {
  let last = -Infinity;
  return items
    .map((item, index) => {
      if (item.at != null) last = item.at;
      return { item, at: last, index };
    })
    .sort((a, b) => a.at - b.at || a.index - b.index)
    .map((entry) => entry.item);
}

export interface ThreadState {
  items: ThreadItem[];
  /** Per-section private state, keyed by section id. */
  slices: Record<string, unknown>;
}

/** Events are plain objects; `type` is namespaced "<section>/<what>". */
export interface ThreadEvent {
  type: string;
  [key: string]: unknown;
}

export type ComposerMode = 'text' | 'search' | 'session';

export type ComposerContribution =
  | { mode: 'session'; Component: ComponentType }
  | { mode: 'search'; submit: (text: string, app: AppCtx) => void };

export interface Commands {
  register(name: string, run: (arg?: unknown) => void): () => void;
  has(name: string): boolean;
  /** Told whenever a command appears or goes away. */
  onChange(listener: () => void): () => void;
  run(name: string, arg?: unknown): void;
}

/** What actions and components get to work with. */
export interface AppCtx {
  getState(): ThreadState;
  dispatch(event: ThreadEvent): void;
  /** Ask for a fresh collection status (after any write). */
  refreshStatus(): void;
  commands: Commands;
  me: Me;
  sections: SectionId[];
}

export interface ItemProps<D = unknown> {
  item: ThreadItem<string, D>;
  /** True for the newest item of the thread. */
  last: boolean;
}

export interface SectionDefinition {
  id: SectionId;
  capability: SectionId;
  reducer: (state: ThreadState, event: ThreadEvent) => ThreadState;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  itemRenderers: Record<string, ComponentType<ItemProps<any>>>;
  /** Buttons at the left of the text field (scan: the camera). */
  composerActions?: ComponentType[];
  /** Takes over the composer when the section needs to. */
  composer?: (state: ThreadState) => ComposerContribution | null;
  /** Handles a message typed in the plain text mode (chat). */
  submitText?: (text: string, app: AppCtx) => void;
  /** Shown under the greeting while the thread is empty. */
  greeting?: ComponentType;
  /** The collection status in the header. */
  headerStatus?: ComponentType;
  accountBlocks?: ComponentType[];
  /** Layers over the thread (sheets). */
  overlays?: ComponentType[];
  /** Rebuild this section's part of the thread after a reload. */
  onResume?: (app: AppCtx) => Promise<ThreadEvent[]>;
}

export type SectionLoader = () => Promise<{ default: SectionDefinition }>;

export const STATUS_EVENT = 'platform/status';
export interface StatusEvent extends ThreadEvent {
  type: typeof STATUS_EVENT;
  status: PlatformStatus;
}

let counter = 0;
export function newId(prefix: string): string {
  counter += 1;
  return `${prefix}-${Date.now().toString(36)}-${counter}`;
}

export function slice<T>(state: ThreadState, id: string, initial: T): T {
  return (state.slices[id] as T | undefined) ?? initial;
}

export function withSlice<T>(state: ThreadState, id: string, value: T): ThreadState {
  return { ...state, slices: { ...state.slices, [id]: value } };
}

export function replaceItem(
  state: ThreadState,
  id: string,
  next: ThreadItem | ThreadItem[] | null,
): ThreadState {
  const items: ThreadItem[] = [];
  for (const item of state.items) {
    if (item.id !== id) items.push(item);
    else if (Array.isArray(next)) items.push(...next);
    else if (next) items.push(next);
  }
  return { ...state, items };
}

export function patchItem<D>(state: ThreadState, id: string, patch: Partial<D>): ThreadState {
  return {
    ...state,
    items: state.items.map((item) =>
      item.id === id ? { ...item, data: { ...(item.data as D), ...patch } } : item,
    ),
  };
}

export function append(state: ThreadState, ...items: ThreadItem[]): ThreadState {
  return { ...state, items: [...state.items, ...items] };
}
