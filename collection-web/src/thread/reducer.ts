import type {
  ComposerContribution,
  ComposerMode,
  SectionDefinition,
  ThreadEvent,
  ThreadState,
} from '../platform/model';

/** Root reducer: every registered section sees every event, in order. */
export function makeReducer(sections: SectionDefinition[]) {
  return (state: ThreadState, event: ThreadEvent): ThreadState =>
    sections.reduce((current, section) => section.reducer(current, event), state);
}

const PRIORITY: ComposerMode[] = ['session', 'search'];

/**
 * Composer mode rules:
 *   open scan session                      → session (two buttons, no text)
 *   unresolved match / "¿Cómo lo buscamos?" → search  (text goes to the search)
 *   otherwise                              → text    (text goes to the chat)
 */
export function composerOf(
  state: ThreadState,
  sections: SectionDefinition[],
): ComposerContribution | null {
  const offered = sections
    .map((section) => section.composer?.(state) ?? null)
    .filter((c): c is ComposerContribution => c !== null);
  for (const mode of PRIORITY) {
    const found = offered.find((c) => c.mode === mode);
    if (found) return found;
  }
  return null;
}

export function composerMode(state: ThreadState, sections: SectionDefinition[]): ComposerMode {
  return composerOf(state, sections)?.mode ?? 'text';
}
