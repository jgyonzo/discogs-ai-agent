// Sections exist in the app only when the platform says the user has them.
import type { SectionId } from './api/types';
import type { SectionDefinition, SectionLoader } from './model';

export const SECTION_ORDER: SectionId[] = ['scan', 'chat', 'collection'];

export function registerSections(
  enabled: readonly string[],
  definitions: SectionDefinition[],
): SectionDefinition[] {
  return SECTION_ORDER.flatMap((id) =>
    definitions.filter((d) => d.id === id && enabled.includes(d.capability)),
  );
}

export interface LoadedSections {
  definitions: SectionDefinition[];
  /** Enabled sections whose code could not be loaded. */
  failed: SectionId[];
}

/** Load only the enabled sections; a failed load affects that one alone. */
export async function loadSections(
  enabled: readonly string[],
  loaders: Partial<Record<SectionId, SectionLoader>>,
): Promise<LoadedSections> {
  const wanted = SECTION_ORDER.filter((id) => enabled.includes(id) && loaders[id]);
  const settled = await Promise.allSettled(wanted.map((id) => loaders[id]!()));
  const definitions: SectionDefinition[] = [];
  const failed: SectionId[] = [];
  settled.forEach((result, index) => {
    if (result.status === 'fulfilled') definitions.push(result.value.default);
    else failed.push(wanted[index]);
  });
  return { definitions: registerSections(enabled, definitions), failed };
}
