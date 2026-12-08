// US7: state of the collection, sync, Account.
import { screen, waitFor, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { capture, renderApp, takePhoto } from '../helpers';
import { candidate, scanResult, status } from '../msw/fixtures';
import { api, apiError } from '../msw/handlers';
import { server } from '../msw/server';

function statuses(...sequence: object[]) {
  let call = 0;
  server.use(
    http.get(api('/api/platform/v1/status'), () => {
      const body = sequence[Math.min(call, sequence.length - 1)];
      call += 1;
      return HttpResponse.json(body);
    }),
  );
  return () => call;
}
const header = () => screen.getByTestId('collection-status');

describe('collection status in the header', () => {
  it('says how many records and how up to date', async () => {
    await renderApp();
    await waitFor(() => expect(header()).toHaveTextContent('402 discos · al día hace 2 h'));
    expect(header().querySelector('[data-dot="ok"]')).not.toBeNull();
  });

  it('shows pending additions right after an add', async () => {
    statuses(status(), status({ state: 'pending_changes', record_count: 403, pending_adds: 1 }));
    server.use(http.post(api('/api/scan/v1/scan'), () => HttpResponse.json(scanResult('s-1', [candidate(101)]))));
    capture('/api/scan/v1/add', () => ({ status: 'added' }));
    const user = await renderApp();
    await waitFor(() => expect(header()).toHaveTextContent('al día'));
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await waitFor(() => expect(header()).toHaveTextContent('403 discos · 1 sin sincronizar'));
    expect(header().querySelector('[data-dot="warn"]')).not.toBeNull();
  });

  it('sync from Account: progress in the header, the app stays usable, back to "al día"', async () => {
    statuses(
      status({ state: 'pending_changes', record_count: 404, pending_adds: 2 }),
      status({ state: 'pending_changes', record_count: 404, pending_adds: 2 }, { state: 'running', done: 120, total: 404 }),
      status({ record_count: 404, synced_at: new Date().toISOString() }, { state: 'complete', finished_at: 'now' }),
    );
    const syncs = capture('/api/collection/v1/sync', () => new Response(JSON.stringify({ status: 'started' }), {
      status: 202, headers: { 'Content-Type': 'application/json' },
    }));
    const user = await renderApp();
    await waitFor(() => expect(header()).toHaveTextContent('2 sin sincronizar'));

    await user.click(screen.getByRole('button', { name: 'Abrir mi cuenta' }));
    const account = await screen.findByRole('dialog', { name: 'Cuenta' });
    expect(within(account).getByText('Conectada como ana_dj')).toBeInTheDocument();
    // opened from the home screen there is no browser bar: the app offers its own reload
    expect(within(account).getByRole('button', { name: 'Recargar la app' })).toBeInTheDocument();
    expect(await within(account).findByText('Sin categoría')).toBeInTheDocument(); // scan folder, by name
    expect(await within(account).findByRole('link', { name: 'Ver mi colección en Discogs' })).toHaveAttribute(
      'href', 'https://www.discogs.com/user/ana_dj/collection',
    );
    // only what exists in this version
    expect(account.textContent).not.toMatch(/consumo|tope|saldo|cerrar sesión|borrar/i);

    await user.click(within(account).getByRole('button', { name: 'Sincronizar' }));
    await waitFor(() => expect(syncs).toHaveLength(1));
    await user.click(within(account).getByRole('button', { name: 'Volver' }));
    await waitFor(() => expect(header()).toHaveTextContent('Sincronizando · 120 de 404'));
    expect(screen.getByPlaceholderText('Preguntá o pedí algo…')).toBeEnabled();
    await waitFor(() => expect(header()).toHaveTextContent('404 discos · al día hace un momento'), { timeout: 4000 });
  });

  it('an interrupted sync leaves ONE line in the thread with "Retomar"', async () => {
    statuses(status({ state: 'incomplete' }, { state: 'partial', done: 212, total: 402, finished_at: 't1' }));
    const syncs = capture('/api/collection/v1/sync', () => ({ status: 'started' }));
    const user = await renderApp();
    expect(await screen.findByText('La sincronización se cortó en 212 de 402.')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Retomar' }));
    await waitFor(() => expect(syncs).toHaveLength(1));
    expect(screen.getAllByText(/La sincronización se cortó/)).toHaveLength(1);
  });

  it('a sync that reached the end but is not complete does not say it was cut', async () => {
    statuses(status({ state: 'incomplete' }, { state: 'partial', done: 409, total: 409, finished_at: 't1' }));
    await renderApp();
    expect(await screen.findByText(/llegó al final, pero quedaron discos sin completar/)).toBeInTheDocument();
    expect(screen.queryByText(/se cortó/)).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Retomar' })).toBeInTheDocument();
  });

  it('a change that came in during the sync offers to sync again', async () => {
    statuses(status({ state: 'changed_during_sync' }, { state: 'stale', finished_at: 't1' }));
    await renderApp();
    expect(await screen.findByText(/Entró un cambio mientras sincronizaba/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sincronizar de nuevo' })).toBeInTheDocument();
    expect(header()).toHaveTextContent('entró un cambio mientras sincronizaba');
  });

  it('with no collection yet it says so and offers to bring it', async () => {
    statuses(status({ state: 'missing', record_count: null, synced_at: null, pending_adds: null }));
    await renderApp();
    expect(await screen.findByText(/primero tengo que traer tu colección/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sincronizar' })).toBeInTheDocument();
    expect(header()).toHaveTextContent('Todavía no traje tu colección');
  });

  it('a sync already running is not an error; a real failure says what to do', async () => {
    statuses(status({ state: 'incomplete' }, { state: 'failed', finished_at: 't1' }));
    let code = 'sync_already_running';
    server.use(http.post(api('/api/collection/v1/sync'), () => apiError(code === 'sync_already_running' ? 409 : 502, code)));
    const user = await renderApp();
    await user.click(await screen.findByRole('button', { name: 'Retomar' }));
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    code = 'discogs_error';
    await user.click(screen.getByRole('button', { name: 'Retomar' }));
    expect(await screen.findByText(/Discogs no respondió/)).toBeInTheDocument();
  });

  it('never shows an internal term', async () => {
    statuses(status({ state: 'pending_changes', pending_adds: null }, { state: 'stale', finished_at: 'x' }));
    await renderApp();
    await waitFor(() => expect(header()).toHaveTextContent('hay cambios sin sincronizar'));
    expect(document.body.textContent).not.toMatch(/snapshot|stale|pending_changes/);
  });
});
