// "Why this edition": only claims a value read from the photo can back.
// Catalog-number comparison mirrors the backend's rule; both sides are
// tested against the same published vectors.
import type { Candidate } from '../../platform/api/types';
import type { TextKey } from '../../platform/i18n/es';

export function normalizeCatno(value: string): string {
  return value.replace(/[ \-./_]/g, '').toLowerCase();
}

/** True when ANY of the candidate's comma-joined numbers equals the searched one. */
export function catnoMatches(searched: string, candidate: string | null | undefined): boolean {
  if (!candidate) return false;
  const wanted = normalizeCatno(searched);
  return candidate
    .split(',')
    .filter((part) => part.trim() !== '')
    .some((part) => normalizeCatno(part) === wanted);
}

export type Evidence = Record<string, unknown>;

function text(value: unknown): string | null {
  return typeof value === 'string' && value.trim() !== '' ? value.trim() : null;
}

export function catnoBacked(evidence: Evidence, candidate: Candidate): boolean {
  const read = text(evidence.catno);
  return read !== null && catnoMatches(read, candidate.catno);
}

export function labelBacked(evidence: Evidence, candidate: Candidate): boolean {
  const read = text(evidence.label)?.toLowerCase();
  if (!read) return false;
  return (candidate.labels ?? []).some((label) => label.trim().toLowerCase() === read);
}

export function whySuggested(evidence: Evidence, candidate: Candidate): TextKey | null {
  const catno = catnoBacked(evidence, candidate);
  const label = labelBacked(evidence, candidate);
  if (catno && label) return 'scan.why.both';
  if (catno) return 'scan.why.catno';
  if (label) return 'scan.why.label';
  return null;
}
