// Structural rules of the app. Each rule's detector is also exercised on a
// seeded violation, so a guard that cannot fail does not pass silently.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { ROOT, imports, sources, target, type Source } from './files';

const ALL = sources();
const area = (path: string) => path.split('/').slice(0, path.startsWith('features/') ? 2 : 1).join('/');

export function crossImports(files: Source[]): string[] {
  const bad: string[] = [];
  for (const file of files) {
    const from = area(file.path);
    for (const spec of imports(file.text)) {
      const to = target(file.path, spec);
      if (to === '') continue;
      if (to.startsWith('..')) bad.push(`${file.path} leaves the component: ${spec}`);
      const dest = area(to);
      if (from.startsWith('features/') && dest !== from && dest !== 'platform') {
        bad.push(`${file.path} (section) imports ${to}`);
      }
      if ((from === 'thread' || from === 'account') && dest.startsWith('features/')) {
        bad.push(`${file.path} imports a section: ${to}`);
      }
      if (from === 'platform' && dest !== 'platform') bad.push(`${file.path} (platform) imports ${to}`);
    }
  }
  return bad;
}

export function unversionedApi(files: Source[]): string[] {
  return files.flatMap((file) =>
    [...file.text.matchAll(/['"`](\/api\/[^'"`]*)['"`]/g)]
      .filter((match) => !/^\/api\/(platform|scan|chat|collection)\/v\d+\//.test(match[1]))
      .map((match) => `${file.path}: ${match[1]}`),
  );
}

export function builtAddresses(files: Source[]): string[] {
  const pattern = /discogs\.com|youtube\.com|youtu\.be|\/release\/|\/master\/|\/user\/|watch_videos/i;
  return files.filter((file) => pattern.test(file.text)).map((file) => file.path);
}

describe('structure', () => {
  it('sections import only the platform; thread and account import no section', () => {
    expect(crossImports(ALL)).toEqual([]);
  });

  it('only the app’s entry point knows the sections, and loads them lazily', () => {
    const knowers = ALL.filter((file) =>
      imports(file.text).some((spec) => target(file.path, spec).startsWith('features/')),
    ).map((file) => file.path);
    expect(knowers.filter((path) => !path.startsWith('features/'))).toEqual(['App.tsx']);
    const app = ALL.find((file) => file.path === 'App.tsx')!.text;
    expect(app).not.toMatch(/^import[^;]*from '\.\/features\//m); // dynamic import() only
  });

  it('the app calls only versioned routes', () => {
    expect(unversionedApi(ALL)).toEqual([]);
  });

  it('never builds a Discogs or YouTube address: links come from the server', () => {
    expect(builtAddresses(ALL)).toEqual([]);
  });

  it('reads nothing of the backend except its two published files', () => {
    const outside = [
      ...sources(join(ROOT, 'tests')).map((f) => ({ ...f, path: `tests/${f.path}` })),
      { path: 'package.json', text: readFileSync(join(ROOT, 'package.json'), 'utf8') },
      { path: 'scripts/check-schema.mjs', text: readFileSync(join(ROOT, 'scripts/check-schema.mjs'), 'utf8') },
    ];
    const allowed = /collection-agent\/contracts\/(collection-api-v1\.openapi\.json|catno-normalization\.vectors\.json)/;
    for (const file of [...ALL, ...outside]) {
      for (const match of file.text.matchAll(/collection-agent\/[\w\-./]*/g)) {
        expect(allowed.test(match[0]), `${file.path}: ${match[0]}`).toBe(true);
      }
    }
    for (const file of ALL) expect(file.text).not.toMatch(/collection-agent|collection_agent/);
  });

  it('holds no secret and persists nothing on the device', () => {
    for (const file of ALL) {
      expect(file.text, file.path).not.toMatch(/localStorage|sessionStorage|indexedDB|document\.cookie/);
      expect(file.text, file.path).not.toMatch(/import\.meta\.env\.VITE_|API_KEY|TOKEN|SECRET/);
    }
  });

  it('never injects markup', () => {
    for (const file of ALL) expect(file.text, file.path).not.toMatch(/dangerouslySetInnerHTML|innerHTML/);
  });
});

describe('the guards detect what they guard against', () => {
  const seeded = (path: string, text: string): Source[] => [{ path, text }];
  it('a section importing another section', () => {
    expect(crossImports(seeded('features/chat/x.ts', "import { a } from '../scan/model';"))).toHaveLength(1);
    expect(crossImports(seeded('features/scan/x.ts', "import { a } from '../../thread/reducer';"))).toHaveLength(1);
    expect(crossImports(seeded('thread/x.ts', "const m = import('../features/scan');"))).toHaveLength(1);
    expect(crossImports(seeded('platform/x.ts', "import { a } from '../thread/model';"))).toHaveLength(1);
    expect(crossImports(seeded('features/scan/x.ts', `import a from '../../../../${'collection'}-agent/src/x';`)).length)
      .toBeGreaterThan(0);
    expect(crossImports(seeded('features/scan/x.ts', "import { a } from '../../platform/model';"))).toEqual([]);
  });
  it('an unversioned route', () => {
    expect(unversionedApi(seeded('x.ts', "api.get('/api/scan')"))).toHaveLength(1);
    expect(unversionedApi(seeded('x.ts', "api.get('/api/scan/v1/scan')"))).toEqual([]);
  });
  it('an address built on the device', () => {
    expect(builtAddresses(seeded('x.ts', 'const u = `https://www.discogs.com/release/${id}`;'))).toHaveLength(1);
  });
});
