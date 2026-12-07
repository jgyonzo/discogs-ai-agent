// Fails when the generated API types are not what the backend's published
// description produces — i.e. when the contract drifted.
import { execFileSync } from 'node:child_process';
import { mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const published = resolve(root, '../collection-agent/contracts/collection-api-v1.openapi.json');
const committed = join(root, 'src/platform/api/schema.d.ts');
const fresh = join(mkdtempSync(join(tmpdir(), 'collection-web-schema-')), 'schema.d.ts');

execFileSync(
  join(root, 'node_modules/.bin/openapi-typescript'),
  [published, '-o', fresh],
  { stdio: ['ignore', 'ignore', 'inherit'] },
);

if (readFileSync(fresh, 'utf8') !== readFileSync(committed, 'utf8')) {
  console.error(
    'The API description changed: src/platform/api/schema.d.ts is out of date.\n' +
      'Run `npm run gen:api`, then fix whatever no longer type-checks.',
  );
  process.exit(1);
}
console.log('API types match the published description.');
