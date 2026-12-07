// Named actions a section offers to whoever is around (e.g. "open the
// camera"), so no section has to import another.
import type { Commands } from './model';

export function createCommands(): Commands {
  const table = new Map<string, (arg?: unknown) => void>();
  return {
    register(name, run) {
      table.set(name, run);
      return () => {
        if (table.get(name) === run) table.delete(name);
      };
    },
    has: (name) => table.has(name),
    run(name, arg) {
      table.get(name)?.(arg);
    },
  };
}
