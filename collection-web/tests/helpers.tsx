import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { App } from '../src/App';
import type { PlatformExtensions } from '../src/platform/extensions';
import type { SectionId } from '../src/platform/api/types';
import type { SectionLoader, ThreadEvent, ThreadState } from '../src/platform/model';
import { makeReducer } from '../src/thread/reducer';
import chat from '../src/features/chat';
import collection from '../src/features/collection';
import scan from '../src/features/scan';
import { api } from './msw/handlers';
import { server } from './msw/server';

export const ALL = [scan, chat, collection];
export const reduceAll = makeReducer(ALL);
export const EMPTY: ThreadState = { items: [], slices: {} };

export function run(events: ThreadEvent[], from: ThreadState = EMPTY): ThreadState {
  return events.reduce(reduceAll, from);
}

export function kinds(state: ThreadState): string[] {
  return state.items.map((item) => item.kind);
}

interface Options {
  loaders?: Partial<Record<SectionId, SectionLoader>>;
  extensions?: PlatformExtensions;
}

/** The whole app against the mock server; resolves once the thread is up. */
export async function renderApp(options: Options = {}) {
  const user = userEvent.setup();
  render(<App {...options} />);
  await screen.findByRole('button', { name: 'Abrir mi cuenta' });
  return user;
}

export function photo(name = 'disco.jpg'): File {
  return new File([new Uint8Array([1, 2, 3])], name, { type: 'image/jpeg' });
}

export async function takePhoto(user: ReturnType<typeof userEvent.setup>, file: File = photo()) {
  await user.upload(screen.getByTestId('camera-input'), file);
}

/** Record every body sent to a POST route while answering with `reply`. */
export function capture<T>(path: string, reply: (body: T, call: number) => Response | object) {
  const bodies: T[] = [];
  server.use(
    http.post(api(path), async ({ request }) => {
      const body = (await request.json()) as T;
      bodies.push(body);
      const answer = reply(body, bodies.length);
      return answer instanceof Response ? answer : HttpResponse.json(answer);
    }),
  );
  return bodies;
}
