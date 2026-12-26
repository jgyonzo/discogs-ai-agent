import { useState } from 'react';
import { t, type TextKey } from '../../platform/i18n/es';
import { Button } from '../../platform/ui';
import type { Evidence } from './why';

/** What the person can check against the record in their hand. Tracks and
 *  free notes are not shown: they are long and say little at a glance. */
const FIELDS: [string, TextKey][] = [
  ['artist', 'scan.read.artist'],
  ['title', 'scan.read.title'],
  ['label', 'scan.read.label'],
  ['catno', 'scan.read.catno'],
  ['barcode', 'scan.read.barcode'],
];
export const VALUE_MAX = 60;

export interface ReadValue {
  key: string;
  name: TextKey;
  value: string;
}

export function readValues(evidence: Evidence | undefined): ReadValue[] {
  const out: ReadValue[] = [];
  for (const [key, name] of FIELDS) {
    const raw = evidence?.[key];
    if (typeof raw !== 'string') continue;
    const text = raw.replace(/\s+/g, ' ').trim();
    if (text === '') continue;
    out.push({ key, name, value: text.length > VALUE_MAX ? `${text.slice(0, VALUE_MAX - 1).trimEnd()}…` : text });
  }
  return out;
}

/** "Artist title" as read, to start a name search from. */
export function nameFromReading(evidence: Evidence | undefined): string {
  const text = (key: string) => {
    const raw = evidence?.[key];
    return typeof raw === 'string' ? raw.replace(/\s+/g, ' ').trim() : '';
  };
  // a typed search carries the name itself: start from it, to fix one word
  return text('q') || [text('artist'), text('title')].filter(Boolean).join(' ');
}

export function ReadValues({ evidence }: { evidence: Evidence | undefined }) {
  const values = readValues(evidence);
  if (values.length === 0) return null;
  return (
    <div data-testid="read-values" className="text-sm">
      <p className="text-muted">{t('scan.read.heading')}</p>
      <dl className="mt-1 grid grid-cols-[auto_1fr] gap-x-3 gap-y-0.5">
        {values.map((entry) => (
          <div key={entry.key} className="contents">
            <dt className="text-faint">{t(entry.name)}</dt>
            <dd className="min-w-0 break-words">{entry.value}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/** The same values behind one control, for a card that has its own point. */
export function ReadValuesToggle({ evidence }: { evidence: Evidence | undefined }) {
  const [open, setOpen] = useState(false);
  if (readValues(evidence).length === 0) return null;
  return (
    <div className="flex flex-col gap-2">
      <Button variant="ghost" onClick={() => setOpen(!open)}>
        {t(open ? 'scan.read.hide' : 'scan.read.show')}
      </Button>
      {open ? <ReadValues evidence={evidence} /> : null}
    </div>
  );
}
