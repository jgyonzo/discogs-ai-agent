// US6: move records, never without confirming — incl. what was just scanned.
import { screen, waitFor, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { capture, renderApp, takePhoto } from '../helpers';
import { candidate, plan, scanResult } from '../msw/fixtures';
import { api, apiError } from '../msw/handlers';
import { server } from '../msw/server';

const ask = async (user: Awaited<ReturnType<typeof renderApp>>, text: string) =>
  user.type(screen.getByPlaceholderText('Preguntá o pedí algo…'), `${text}{Enter}`);

function proposes(over = {}) {
  return capture('/api/chat/v1/messages', () => ({
    reply: 'Preparé el movimiento.', blocks: [], pending_plan: plan(over),
  }));
}

describe('move plan', () => {
  it('shows what moves where; nothing is sent until the named button is tapped', async () => {
    proposes();
    const confirms = capture<{ plan_id: string }>('/api/chat/v1/plan/confirm', () => ({
      target_folder: 'Techno',
      moves: [
        { display: 'Artista - Uno', result: 'ok', error: null },
        { display: 'Artista - Dos', result: 'ok', error: null },
      ],
    }));
    const user = await renderApp();
    await ask(user, 'mové mis discos de Artista a Techno');
    expect(await screen.findByText('Mover 2 discos a «Techno»')).toBeInTheDocument();
    expect(screen.getByText('Todavía no se movió nada.')).toBeInTheDocument();
    expect(confirms).toHaveLength(0);

    await user.click(screen.getByRole('button', { name: 'Mover 2 discos' }));
    expect(await screen.findByText('Moví 2 discos a «Techno»')).toBeInTheDocument();
    expect(confirms).toEqual([{ plan_id: 'plan-1' }]);
    expect(screen.queryByRole('button', { name: 'Mover 2 discos' })).not.toBeInTheDocument();
  });

  it('cancelling moves nothing', async () => {
    proposes();
    const confirms = capture('/api/chat/v1/plan/confirm', () => ({}));
    const cancels = capture<{ plan_id: string }>('/api/chat/v1/plan/cancel', () => ({ status: 'cancelled' }));
    const user = await renderApp();
    await ask(user, 'mové');
    await user.click(await screen.findByRole('button', { name: 'Cancelar' }));
    expect(await screen.findByText('Cancelado. No se movió nada.')).toBeInTheDocument();
    expect(cancels).toEqual([{ plan_id: 'plan-1' }]);
    expect(confirms).toHaveLength(0);
  });

  it('the card stops being tappable the moment it is tapped', async () => {
    proposes();
    let release: (() => void) | undefined;
    let calls = 0;
    server.use(
      http.post(api('/api/chat/v1/plan/confirm'), async () => {
        calls += 1;
        await new Promise<void>((resolve) => { release = resolve; });
        return HttpResponse.json({ target_folder: 'Techno', moves: [] });
      }),
    );
    const user = await renderApp();
    await ask(user, 'mové');
    await user.click(await screen.findByRole('button', { name: 'Mover 2 discos' }));
    expect(await screen.findByText('Moviendo…')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Mover 2 discos' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Cancelar' })).not.toBeInTheDocument();
    expect(calls).toBe(1);
    release?.();
  });

  it('says a folder will be created, and reports partial failures in its own words', async () => {
    proposes({ creates_folder: true, target_folder: 'viaje (new)', target_folder_name: 'viaje', move_count: 3 });
    capture('/api/chat/v1/plan/confirm', () => ({
      target_folder: 'viaje (new)',
      moves: [
        { display: 'A - Uno', result: 'ok', error: null },
        { display: 'A - Dos', result: 'failed', error: 'instance no longer found in the collection (moved or removed on Discogs since the last sync)' },
        { display: 'A - Tres', result: 'failed', error: 'HTTP 500 upstream exploded' },
      ],
    }));
    const user = await renderApp();
    await ask(user, 'mové');
    expect(await screen.findByText('Mover 3 discos a una carpeta nueva, «viaje»')).toBeInTheDocument();
    expect(screen.queryByText(/\(new\)/)).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Mover 3 discos' }));
    expect(await screen.findByText('Moví 1 de 3 discos a «viaje»')).toBeInTheDocument();
    expect(screen.getByText('A - Dos — No se movió: ya no está en tu colección')).toBeInTheDocument();
    expect(screen.getByText(/A - Tres — No se movió: no se pudo mover/)).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/instance|HTTP 500|upstream/);
  });

  it('a plan that is no longer valid says so', async () => {
    proposes();
    server.use(http.post(api('/api/chat/v1/plan/confirm'), () => apiError(409, 'no_pending_plan')));
    const user = await renderApp();
    await ask(user, 'mové');
    await user.click(await screen.findByRole('button', { name: 'Mover 2 discos' }));
    expect(await screen.findByText(/ya no está vigente/)).toBeInTheDocument();
  });

  it('a pending plan survives a reload', async () => {
    server.use(
      http.get(api('/api/chat/v1/history'), () =>
        HttpResponse.json({ entries: [], pending_plan: plan(), snapshot_state: 'complete' }),
      ),
    );
    await renderApp();
    expect(await screen.findByRole('button', { name: 'Mover 2 discos' })).toBeInTheDocument();
  });
});

describe('moving what a session just added (no sync needed)', () => {
  async function finishedSession() {
    let n = 0;
    server.use(
      http.post(api('/api/scan/v1/scan'), () => {
        n += 1;
        return HttpResponse.json(scanResult(`s-${n}`, [candidate(100 + n)]));
      }),
    );
    const adds = capture('/api/scan/v1/add', () => ({ status: 'added' }));
    const user = await renderApp();
    for (let i = 1; i <= 2; i += 1) {
      await takePhoto(user);
      await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
      await waitFor(() => expect(adds).toHaveLength(i));
    }
    await screen.findByRole('button', { name: 'Moverlos a una carpeta' });
    return user;
  }

  it('the card’s button → folder → plan with the real count → nothing sent until confirmed', async () => {
    const built = capture<Record<string, unknown>>('/api/chat/v1/plan/from-scans', () => ({
      pending_plan: plan({ plan_id: 'p-scan', move_count: 2 }), not_found: [],
    }));
    const confirms = capture<{ plan_id: string }>('/api/chat/v1/plan/confirm', () => ({
      target_folder: 'Techno', moves: [{ display: 'A', result: 'ok', error: null }, { display: 'B', result: 'ok', error: null }],
    }));
    const user = await finishedSession();
    await user.click(screen.getByRole('button', { name: 'Moverlos a una carpeta' }));
    const sheet = await screen.findByRole('dialog', { name: 'Elegir carpeta' });
    // the folder scanned records already go to is not offered
    await within(sheet).findByText('Techno');
    expect(within(sheet).queryByText('Sin categoría')).not.toBeInTheDocument();
    await user.click(within(sheet).getByRole('button', { name: /Techno/ }));

    expect(await screen.findByText('Mover 2 discos a «Techno»')).toBeInTheDocument();
    expect(built).toEqual([{ scan_ids: ['s-1', 's-2'], target_folder_name: 'Techno', create_if_missing: false }]);
    expect(confirms).toHaveLength(0);
    expect(screen.getByText('Sesión terminada')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Mover 2 discos' }));
    expect(await screen.findByText('Moví 2 discos a «Techno»')).toBeInTheDocument();
    expect(confirms).toEqual([{ plan_id: 'p-scan' }]);
  });

  it('a new folder is asked for by name and created only on confirmation', async () => {
    const built = capture<Record<string, unknown>>('/api/chat/v1/plan/from-scans', () => ({
      pending_plan: plan({ creates_folder: true, target_folder_name: 'viaje', target_folder: 'viaje (new)' }),
      not_found: [],
    }));
    const user = await finishedSession();
    await user.click(screen.getByRole('button', { name: 'Moverlos a una carpeta' }));
    await user.type(await screen.findByPlaceholderText('Nombre de la carpeta'), 'viaje{Enter}');
    expect(await screen.findByText('Mover 2 discos a una carpeta nueva, «viaje»')).toBeInTheDocument();
    expect(built[0]).toMatchObject({ target_folder_name: 'viaje', create_if_missing: true });
  });

  it('a refusal stays in the picker with its reason', async () => {
    server.use(http.post(api('/api/chat/v1/plan/from-scans'), () => apiError(400, 'invalid_target_folder')));
    const user = await finishedSession();
    await user.click(screen.getByRole('button', { name: 'Moverlos a una carpeta' }));
    await user.click(await screen.findByRole('button', { name: /viaje/ }));
    expect(await screen.findByText('Esa carpeta no puede recibir discos. Elegí otra.')).toBeInTheDocument();
    expect(screen.getByRole('dialog', { name: 'Elegir carpeta' })).toBeInTheDocument();
  });

  it('closing the picker asks nothing of the server', async () => {
    const built = capture('/api/chat/v1/plan/from-scans', () => ({}));
    const user = await finishedSession();
    await user.click(screen.getByRole('button', { name: 'Moverlos a una carpeta' }));
    const sheet = await screen.findByRole('dialog', { name: 'Elegir carpeta' });
    await user.click(within(sheet).getByRole('button', { name: 'Cerrar' }));
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
    expect(built).toHaveLength(0);
  });
});
