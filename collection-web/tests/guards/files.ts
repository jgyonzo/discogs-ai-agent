import { readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, join, relative, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '../..');
export const SRC = join(ROOT, 'src');

export function walk(dir: string): string[] {
  return readdirSync(dir).flatMap((name) => {
    const path = join(dir, name);
    return statSync(path).isDirectory() ? walk(path) : [path];
  });
}

export interface Source {
  path: string; // relative to src/
  text: string;
}

export function sources(dir: string = SRC): Source[] {
  return walk(dir)
    .filter((path) => /\.(ts|tsx)$/.test(path) && !path.endsWith('schema.d.ts'))
    .map((path) => ({ path: relative(SRC, path), text: readFileSync(path, 'utf8') }));
}

export function imports(text: string): string[] {
  const found: string[] = [];
  const pattern = /(?:import|export)\s[^'"]*?from\s*['"]([^'"]+)['"]|import\(\s*['"]([^'"]+)['"]\s*\)|import\s+['"]([^'"]+)['"]/g;
  for (const match of text.matchAll(pattern)) found.push(match[1] ?? match[2] ?? match[3]);
  return found;
}

/** Where a relative import lands, relative to src/ ('' for packages). */
export function target(from: string, spec: string): string {
  if (!spec.startsWith('.')) return '';
  return relative(SRC, resolve(SRC, dirname(from), spec));
}
