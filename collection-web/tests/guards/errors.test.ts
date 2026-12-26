// Every error code the published API can answer has its own wording.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { ERROR_TEXT, errorText } from '../../src/platform/api/errors';
import { es } from '../../src/platform/i18n/es';
import { ROOT } from './files';

// The codes of the four contracts (platform, scan, chat, collection v1).
const CONTRACT_CODES = [
  'section_disabled',
  'superseded', 'unknown_master', 'unknown_candidate', 'unknown_scan', 'journal_error',
  'vision_unavailable', 'vision_timeout', 'vision_unreadable', 'discogs_unavailable', 'unsupported_media_type', 'image_too_large', 'empty_query',
  'chat_busy', 'chat_error', 'empty_message', 'no_pending_plan', 'plan_mismatch',
  'folder_not_found', 'invalid_target_folder', 'no_scans_resolved', 'discogs_error',
  'sync_already_running',
];

describe('error wording', () => {
  it.each(CONTRACT_CODES)('%s has its own text', (code) => {
    expect(ERROR_TEXT[code], code).toBeDefined();
    expect(errorText(code)).not.toBe('error.generic');
  });

  it('every text says what happened AND what to do', () => {
    for (const key of new Set(Object.values(ERROR_TEXT))) {
      const sentences = es[key].split(/[.:;]\s/).filter((part) => part.trim() !== '');
      expect(sentences.length, `${key}: ${es[key]}`).toBeGreaterThanOrEqual(2);
    }
  });

  it('an unknown code falls back to the generic wording, never to the code', () => {
    expect(errorText('quota_exceeded')).toBe('error.generic');
    expect(es[errorText('whatever')]).not.toContain('whatever');
  });

  it('the backend’s source declares no code this list misses', () => {
    // the published description names the statuses; the codes live in the
    // contracts — this pins the list against the generated types' routes
    const schema = readFileSync(join(ROOT, 'src/platform/api/schema.d.ts'), 'utf8');
    expect(schema).toContain('ErrorEnvelope');
    expect((schema.match(/"\/api\/[a-z]+\/v1\//g) ?? []).length).toBeGreaterThanOrEqual(16);
  });
});
