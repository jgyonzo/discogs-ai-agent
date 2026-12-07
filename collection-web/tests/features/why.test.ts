import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { catnoMatches, normalizeCatno, whySuggested } from '../../src/features/scan/why';
import { candidate } from '../msw/fixtures';

// the published file shared with the backend, which runs the same vectors
const VECTORS = JSON.parse(
  readFileSync(
    resolve(
      dirname(fileURLToPath(import.meta.url)),
      '../../../collection-agent/contracts/catno-normalization.vectors.json',
    ),
    'utf8',
  ),
) as {
  normalize: { input: string; normalized: string }[];
  matches: { searched: string; candidate: string; match: boolean }[];
};

describe('catalog-number comparison mirrors the backend', () => {
  it.each(VECTORS.normalize)('normalizes "$input"', ({ input, normalized }) => {
    expect(normalizeCatno(input)).toBe(normalized);
  });
  it.each(VECTORS.matches)('"$searched" vs "$candidate"', ({ searched, candidate: c, match }) => {
    expect(catnoMatches(searched, c)).toBe(match);
  });
  it('has enough vectors to mean something', () => {
    expect(VECTORS.normalize.length).toBeGreaterThanOrEqual(12);
  });
});

describe('why this edition', () => {
  const c = candidate(1, { catno: 'PERL 15', labels: ['Perlon'] });
  it('claims only what a value read from the photo backs', () => {
    expect(whySuggested({ catno: 'perl-15', label: 'perlon' }, c)).toBe('scan.why.both');
    expect(whySuggested({ catno: 'PERL15' }, c)).toBe('scan.why.catno');
    expect(whySuggested({ label: 'Perlon' }, c)).toBe('scan.why.label');
  });
  it('says nothing when nothing backs it', () => {
    expect(whySuggested({}, c)).toBeNull();
    expect(whySuggested({ catno: 'PERL 150', label: 'Other' }, c)).toBeNull();
    expect(whySuggested({ catno: '', label: null, artist: 'Perlon' }, c)).toBeNull();
    expect(whySuggested({ catno: 'PERL 15' }, candidate(2, { catno: null, labels: [] }))).toBeNull();
  });
});
