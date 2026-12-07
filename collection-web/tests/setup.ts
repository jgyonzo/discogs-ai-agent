import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterAll, afterEach, beforeAll } from 'vitest';
import { server } from './msw/server';

beforeAll(() => {
  server.listen({ onUnhandledRequest: 'error' });
  // jsdom's FormData and AbortSignal are not the ones Node's fetch
  // understands. For the mock server an upload only needs to arrive, and
  // an abort only needs to reject the caller the way a browser does.
  const mocked = globalThis.fetch;
  globalThis.fetch = (input, init) => {
    const { signal, ...rest } = init ?? {};
    const request = mocked(input, rest.body instanceof FormData ? { ...rest, body: 'photo' } : rest);
    if (!signal) return request;
    return new Promise((resolve, reject) => {
      const abort = () => reject(new DOMException('aborted', 'AbortError'));
      if (signal.aborted) return abort();
      signal.addEventListener('abort', abort);
      request.then(resolve, reject);
    });
  };
});
afterEach(() => {
  cleanup();
  server.resetHandlers();
});
afterAll(() => server.close());

// jsdom has no object URLs and no scrolling
if (!URL.createObjectURL) {
  URL.createObjectURL = () => 'blob:preview';
  URL.revokeObjectURL = () => {};
}
if (typeof Element !== 'undefined') Element.prototype.scrollIntoView = () => {};
