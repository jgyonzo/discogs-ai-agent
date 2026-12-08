// Provisional visual tokens taken from the B-screens. The visual identity
// is defined later as its own design system; everything reads from here.
export const colors = {
  bg: '#14161A',
  surface: '#1F232A',
  raised: '#2A2F38',
  line: '#343A44',
  text: '#F2F0EB',
  muted: '#A9AEB8',
  faint: '#5A6270',
  accent: '#F5B83D',
  onAccent: '#1A1404',
  ok: '#6FD3A5',
  warn: '#F5B83D',
  danger: '#FF9B8C',
  dangerStrong: '#C8553D',
  link: '#8FD0E6',
} as const;

export const radii = { card: '14px', bubble: '18px', pill: '22px', thumb: '5px' } as const;

/** Smallest side of anything tappable, in px. */
export const TOUCH_MIN = 44;
