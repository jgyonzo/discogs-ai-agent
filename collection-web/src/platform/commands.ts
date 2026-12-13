// Named actions a section offers to whoever is around (e.g. "open the
// camera"), so no section has to import another.
import type { Commands } from './model';

export function createCommands(): Commands {
  const table = new Map<string, (arg?: unknown) => void>();
  const listeners = new Set<() => void>();
  const changed = () => listeners.forEach((listener) => listener());
  return {
    register(name, run) {
      table.set(name, run);
      changed();
      return () => {
        if (table.get(name) === run) {
          table.delete(name);
          changed();
        }
      };
    },
    has: (name) => table.has(name),
    onChange(listener) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    run(name, arg) {
      table.get(name)?.(arg);
    },
  };
}
