import { afterEach, describe, expect, it, vi } from 'vitest';
import { trackVisibleHeight } from '../../src/platform/viewport';

afterEach(() => vi.unstubAllGlobals());

describe('visible height', () => {
  it('follows the visible area so the keyboard never covers the composer', () => {
    const listeners: Record<string, () => void> = {};
    const viewport = {
      height: 844,
      addEventListener: (name: string, fn: () => void) => { listeners[name] = fn; },
      removeEventListener: (name: string) => { delete listeners[name]; },
    };
    vi.stubGlobal('visualViewport', viewport);
    const target = document.createElement('div');
    const stop = trackVisibleHeight(target);
    expect(target.style.getPropertyValue('--app-height')).toBe('844px');
    viewport.height = 508.4; // keyboard open
    listeners.resize();
    expect(target.style.getPropertyValue('--app-height')).toBe('508px');
    stop();
    expect(listeners).toEqual({});
  });

  it('does nothing where the browser does not report it', () => {
    vi.stubGlobal('visualViewport', undefined);
    const target = document.createElement('div');
    trackVisibleHeight(target)();
    expect(target.style.getPropertyValue('--app-height')).toBe('');
  });
});
