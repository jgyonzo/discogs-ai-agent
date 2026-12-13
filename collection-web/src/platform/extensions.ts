// Room for later designs (waiting for approval, first use, low balance):
// places the platform itself can fill without touching any section.
// Unused in this version.
import type { ComponentType, ReactNode } from 'react';
import type { Me } from './api/types';
import type { ItemProps, ThreadItem } from './model';

export interface PlatformExtensions {
  /** A screen shown INSTEAD of the thread when it returns one. */
  gate?: (me: Me) => ReactNode | null;
  /** Thread cards placed by the platform, not by a section. */
  platformItems?: ThreadItem[];
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  platformItemRenderers?: Record<string, ComponentType<ItemProps<any>>>;
  /** A mark on the avatar (e.g. a low-balance dot). */
  avatarIndicator?: ReactNode;
}
