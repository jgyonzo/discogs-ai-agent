// US2: a stack of records in one session.
import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { capture, renderApp, takePhoto } from '../helpers';
import { candidate, scanResult } from '../msw/fixtures';
import { api } from '../msw/handlers';
import { server } from '../msw/server';

function scans(results: (n: number) => object) {
  let call = 0;
  server.use(
    http.post(api('/api/scan/v1/scan'), () => {
      call += 1;
      return HttpResponse.json(results(call));
    }),
  );
}
const addAlways = () =>
  capture<Record<string, unknown>>('/api/scan/v1/add', () => ({ status: 'added' }));
const composer = () => document.querySelector('[data-composer]')!.getAttribute('data-composer');

describe('scan session', () => {
  it('five scans, four adds, one left: ONE card with the right counts', async () => {
    scans((n) => scanResult(`s-${n}`, [candidate(100 + n, { title: `Disco ${n}` })]));
    const adds = addAlways();
    const skips = capture<Record<string, unknown>>('/api/scan/v1/skip', () => ({ status: 'skipped' }));
    const user = await renderApp();
    expect(composer()).toBe('text');

    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await screen.findByText('Sesión de escaneo');
    // back in the conversation: the message field and the camera are there
    expect(composer()).toBe('text');
    expect(screen.getByPlaceholderText('Preguntá o pedí algo…')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Moverlo a una carpeta' })).toBeInTheDocument();

    for (let n = 2; n <= 5; n += 1) {
      await takePhoto(user);
      await screen.findByText(`Disco ${n}`);
      if (n !== 3) {
        await user.click(screen.getByRole('button', { name: 'Agregar a mi colección' }));
        await waitFor(() => expect(adds).toHaveLength(n < 3 ? n : n - 1));
      }
    }
    expect(screen.getAllByText('Sesión de escaneo')).toHaveLength(1);
    expect(screen.getByTestId('session-summary')).toHaveTextContent('4 agregados · 1 salteado');
    expect(skips).toHaveLength(0); // the server closes a superseded scan by itself

    expect(screen.getByRole('button', { name: 'Moverlos a una carpeta' })).toBeInTheDocument();
  });

  it('a chat message closes the card; the next add starts a new one below', async () => {
    scans((n) => scanResult(`s-${n}`, [candidate(100 + n)]));
    const adds = addAlways();
    capture('/api/chat/v1/messages', () => ({ reply: 'Tenés 405.', pending_plan: null, blocks: [] }));
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await screen.findByText('Sesión de escaneo');
    await user.type(screen.getByPlaceholderText('Preguntá o pedí algo…'), 'cuántos tengo{Enter}');
    expect(await screen.findByText('Tenés 405.')).toBeInTheDocument();
    expect(screen.getByText('Sesión terminada')).toBeInTheDocument();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await waitFor(() => expect(adds).toHaveLength(2));
    await screen.findByText('Sesión de escaneo');
    const order = [...document.querySelectorAll('[data-kind]')].map((el) => el.getAttribute('data-kind'));
    expect(order).toEqual(['session', 'user', 'agent', 'session']);
  });

  it('asking to move with a suggestion still showing keeps the suggestion', async () => {
    scans((n) => scanResult(`s-${n}`, [candidate(100 + n)]));
    addAlways();
    const skips = capture<Record<string, unknown>>('/api/scan/v1/skip', () => ({ status: 'skipped' }));
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await screen.findByText('Sesión de escaneo');
    await takePhoto(user);
    await screen.findByText('Creo que es esta edición:');
    await user.click(screen.getByRole('button', { name: 'Moverlo a una carpeta' }));
    expect(await screen.findByRole('dialog', { name: 'Elegir carpeta' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Agregar a mi colección' })).toBeInTheDocument();
    expect(skips).toHaveLength(0);
  });

  it('thirty adds still render one card', async () => {
    scans((n) => scanResult(`s-${n}`, [candidate(100 + n, { title: `Disco ${n}` })]));
    const adds = addAlways();
    const user = await renderApp();
    for (let n = 1; n <= 30; n += 1) {
      await takePhoto(user);
      await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
      await waitFor(() => expect(adds).toHaveLength(n));
    }
    await waitFor(() => expect(screen.getByTestId('session-summary')).toHaveTextContent('30 agregados'));
    expect(document.querySelectorAll('[data-kind="session"]')).toHaveLength(1);
  }, 30000);

  it('a record not found in a session asks how to search; typing finds it', async () => {
    scans((n) =>
      n === 2
        ? scanResult('s-2', [], { evidence_summary: { kinds: ['artist_title'], fields: {} } })
        : scanResult(`s-${n}`, [candidate(100 + n)]),
    );
    server.use(
      http.get(api('/api/scan/v1/search'), () =>
        HttpResponse.json(scanResult('s-9', [candidate(909, { title: 'Por nombre' })], { source: 'manual_search' })),
      ),
    );
    const adds = addAlways();
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await screen.findByText('Sesión de escaneo');
    await takePhoto(user);
    expect(await screen.findByText(/Leí la foto pero no encontré el disco/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sacar otra foto' })).toBeInTheDocument();
    expect(screen.getByTestId('session-summary')).toHaveTextContent(/^1 agregado$/);
    await user.type(screen.getByPlaceholderText('O escribí artista y título…'), 'Sergio Mendes Greatest Hits{Enter}');
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await waitFor(() => expect(adds).toHaveLength(2));
    await waitFor(() => expect(screen.getByTestId('session-summary')).toHaveTextContent(/^2 agregados$/));
    expect(document.querySelectorAll('[data-kind="session"]')).toHaveLength(1);
  });

  it('after a reload the records added in this server session are one finished card', async () => {
    server.use(
      http.get(api('/api/scan/v1/session'), () =>
        HttpResponse.json({
          session_id: 'x',
          entries: [
            { ts: 't', seq: 3, scan_id: 'x-3', outcome: 'skipped', source: 'photo' },
            { ts: 't', seq: 2, scan_id: 'x-2', outcome: 'added', source: 'photo', release_title: 'Segundo', duplicate_add: true },
            { ts: 't', seq: 1, scan_id: 'x-1', outcome: 'added', source: 'photo', release_title: 'Primero' },
          ],
        }),
      ),
    );
    await renderApp();
    expect(await screen.findByText('Sesión terminada')).toBeInTheDocument();
    const rows = screen.getAllByRole('listitem').map((li) => li.textContent);
    expect(rows.join('|')).toMatch(/Primero.*Segundo/);
    // the log's three discarded tries are not this stack's business
    expect(screen.getByTestId('session-summary')).toHaveTextContent(/^2 agregados$/);
    // drawn before the chat section offered it: the button still appears
    expect(await screen.findByRole('button', { name: 'Moverlos a una carpeta' })).toBeInTheDocument();
    expect(composer()).toBe('text');
  });
});
