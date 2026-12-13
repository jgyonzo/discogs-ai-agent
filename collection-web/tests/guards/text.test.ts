// What the person reads: Spanish, no internal term, one catalog.
import { describe, expect, it } from 'vitest';
import { es } from '../../src/platform/i18n/es';
import { sources, type Source } from './files';

const BANNED = /snapshot|stale|no_match|release|pressing|prensaje|uncategorized|\b[a-z]+_[a-z_]+\b/i;
const TSX = sources().filter((file) => file.path.endsWith('.tsx'));

/** Letters between tags or in user-facing attributes, written in place. */
export function literals(file: Source): string[] {
  const found: string[] = [];
  const noComments = file.text.replace(/\/\*[\s\S]*?\*\/|^\s*\/\/.*$/gm, '');
  for (const match of noComments.matchAll(/>([^<>{}]*[A-Za-zÁÉÍÓÚáéíóúñÑ¿¡]{2,}[^<>{}]*)</g)) {
    const text = match[1].trim();
    // generic type arguments and comparisons are not text nodes
    if (/[=;()|&:]/.test(text) || /^[A-Z]\w*(\[\])?$/.test(text)) continue;
    if (/^[\w.]+ \?$/.test(text)) continue; // the head of a ternary after a comparison
    found.push(text);
  }
  for (const match of noComments.matchAll(/\b(aria-label|placeholder|title|alt|label|closeLabel)="([^"]*[A-Za-z]{2,}[^"]*)"/g)) {
    found.push(`${match[1]}="${match[2]}"`);
  }
  return found;
}

export function rawControls(file: Source): string[] {
  return [...file.text.matchAll(/<button\b|<a\s[^>]*onClick|<a\s[^>]*href/g)].map((m) => `${file.path}: ${m[0]}`);
}

describe('text', () => {
  it('no catalog text carries an internal term or a code', () => {
    for (const [key, value] of Object.entries(es)) {
      expect(BANNED.test(value), `${key}: ${value}`).toBe(false);
    }
  });

  it('every catalog text is non-empty Spanish prose', () => {
    for (const [key, value] of Object.entries(es)) {
      expect(value.trim().length, key).toBeGreaterThan(0);
      expect(value, key).not.toMatch(/\b(the|your|click|loading|retry|error)\b/i);
    }
  });

  it('no user-visible text is written outside the catalog', () => {
    for (const file of TSX) expect(literals(file), file.path).toEqual([]);
  });

  it('interactive elements exist only as platform primitives', () => {
    for (const file of TSX.filter((f) => !f.path.startsWith('platform/ui/'))) {
      expect(rawControls(file), file.path).toEqual([]);
    }
  });

  it('the guards detect what they guard against', () => {
    const seeded = (text: string): Source => ({ path: 'features/x/X.tsx', text });
    expect(literals(seeded('<p>Agregar a mi colección</p>'))).toHaveLength(1);
    expect(literals(seeded('<input placeholder="Buscar" />'))).toHaveLength(1);
    expect(literals(seeded("<p>{t('scan.camera')}</p>"))).toEqual([]);
    expect(rawControls(seeded('<button onClick={go}>x</button>'))).toHaveLength(1);
    expect(rawControls(seeded('<a href={url}>x</a>'))).toHaveLength(1);
    expect(BANNED.test('snapshot: stale')).toBe(true);
    expect(BANNED.test('quota_exceeded')).toBe(true);
  });
});
