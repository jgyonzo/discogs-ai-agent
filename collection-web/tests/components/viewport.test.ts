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

describe('thread stays at the end when the visible area shrinks', () => {
  async function setup() {
    const { keepBottomOnResize } = await import('../../src/thread/Thread');
    let resized = () => {};
    vi.stubGlobal('ResizeObserver', class {
      constructor(fn: () => void) { resized = fn; }
      observe() {}
      disconnect() {}
    });
    const el = document.createElement('div');
    const size = { scrollHeight: 2000, clientHeight: 600 };
    Object.defineProperty(el, 'scrollHeight', { get: () => size.scrollHeight });
    Object.defineProperty(el, 'clientHeight', { get: () => size.clientHeight });
    const stop = keepBottomOnResize(el);
    return { el, size, resized: () => resized(), stop };
  }

  it('reading the latest: the keyboard opening keeps the latest in view', async () => {
    const { el, size, resized } = await setup();
    el.scrollTop = 1400; // at the end
    el.dispatchEvent(new Event('scroll'));
    size.clientHeight = 300; // keyboard open
    resized();
    expect(el.scrollTop).toBe(2000);
  });

  it('reading further up: the place is kept', async () => {
    const { el, size, resized } = await setup();
    el.scrollTop = 400;
    el.dispatchEvent(new Event('scroll'));
    size.clientHeight = 300;
    resized();
    expect(el.scrollTop).toBe(400);
  });
});
