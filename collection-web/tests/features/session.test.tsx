// US2: a stack of records in one session.
import { screen, waitFor, within } from '@testing-library/react';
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
    // the text field is gone: scanning and chatting do not mix
    expect(composer()).toBe('session');
    expect(screen.queryByPlaceholderText('Preguntá o pedí algo…')).not.toBeInTheDocument();
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();

    for (let n = 2; n <= 5; n += 1) {
      await user.click(screen.getByRole('button', { name: 'Escanear el siguiente' }));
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

    await user.click(screen.getByRole('button', { name: 'Terminar' }));
    expect(await screen.findByText('Sesión terminada')).toBeInTheDocument();
    expect(composer()).toBe('text');
    expect(screen.getByText('Sumaste 4 discos. ¿Querés moverlos a una carpeta?')).toBeInTheDocument();
  });

  it('"Terminar" with a suggestion unresolved skips it on the server', async () => {
    scans((n) => scanResult(`s-${n}`, [candidate(100 + n)]));
    addAlways();
    const skips = capture<Record<string, unknown>>('/api/scan/v1/skip', () => ({ status: 'skipped' }));
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await screen.findByText('Sesión de escaneo');
    await takePhoto(user);
    await screen.findByText('Creo que es esta edición:');
    await user.click(screen.getByRole('button', { name: 'Terminar' }));
    await waitFor(() => expect(skips).toEqual([{ scan_id: 's-2', release_id: null }]));
    expect(screen.getByTestId('session-summary')).toHaveTextContent('1 agregado · 1 salteado');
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

  it('an unrecognized photo in a session is a row that can be retried', async () => {
    scans((n) =>
      n === 2
        ? scanResult('s-2', [], { evidence_summary: { kinds: [], fields: {} } })
        : scanResult(`s-${n}`, [candidate(100 + n)]),
    );
    addAlways();
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await screen.findByText('Sesión de escaneo');
    await takePhoto(user);
    const card = (await screen.findByText('Foto sin reconocer')).closest('section')!;
    expect(within(card).getByRole('button', { name: 'Reintentar' })).toBeInTheDocument();
    expect(screen.getByTestId('session-summary')).toHaveTextContent('1 agregado · 1 salteado');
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
    expect(screen.getByTestId('session-summary')).toHaveTextContent('2 agregados · 1 salteado');
    expect(composer()).toBe('text');
  });
});
