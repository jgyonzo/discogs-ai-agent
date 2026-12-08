// US5 + US8: ask and get answers with the records; errors say what to do.
import { screen, waitFor, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import { capture, renderApp } from '../helpers';
import { api, apiError } from '../msw/handlers';
import { server } from '../msw/server';

const RECORDS = {
  type: 'records', count: 7, truncated: true,
  rows: [
    { instance_id: 11, release_url: 'https://www.discogs.com/release/101', title: 'Alcachofa',
      artists: ['Ricardo Villalobos'], year: 2003, folder_id: 3, folder: 'Techno', thumb_url: 'https://img.example/a.jpg' },
    { instance_id: 12, release_url: 'https://www.discogs.com/release/102', title: 'Sin tapa',
      artists: [], year: null, folder_id: 1, folder: 'Uncategorized', thumb_url: null },
  ],
};
const PLAYLIST = {
  type: 'playlist', name: 'Noche techno', record_count: 3, video_count: 5,
  links: [
    { url: 'https://www.youtube.com/watch_videos?video_ids=a,b', label: 'link 1', video_count: 2 },
    { url: 'https://www.youtube.com/watch_videos?video_ids=c', label: 'link 2', video_count: 3 },
  ],
  skipped: [{ display: 'X — Y', reason: 'no_videos' }],
};
const answer = (reply: string, blocks: object[] = []) => ({ reply, pending_plan: null, blocks });
const ask = async (user: Awaited<ReturnType<typeof renderApp>>, text: string) =>
  user.type(screen.getByPlaceholderText('Preguntá o pedí algo…'), `${text}{Enter}`);

describe('chat in the thread', () => {
  it('starts with a greeting and suggestions that are sent as messages', async () => {
    const sent = capture<{ text: string }>('/api/chat/v1/messages', () => answer('Tenés 402 discos.'));
    const user = await renderApp();
    expect(screen.getByText('Hola. ¿Qué hacemos con tu colección?')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Escanear un disco' })).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: '¿Cuántos discos tengo?' }));
    expect(await screen.findByText('Tenés 402 discos.')).toBeInTheDocument();
    expect(sent).toEqual([{ text: '¿Cuántos discos tengo?' }]);
    expect(screen.queryByText('Hola. ¿Qué hacemos con tu colección?')).not.toBeInTheDocument();
  });

  it('shows listed records as rows built by the server', async () => {
    capture('/api/chat/v1/messages', () => answer('Filtré por estilo techno: son 7.', [RECORDS]));
    const user = await renderApp();
    await ask(user, 'mis discos de techno');
    expect(await screen.findByText('Filtré por estilo techno: son 7.')).toBeInTheDocument();
    const first = screen.getByRole('link', { name: /Ricardo Villalobos — Alcachofa/ });
    expect(first).toHaveAttribute('href', 'https://www.discogs.com/release/101');
    expect(within(first).getByText('2003 · Techno')).toBeInTheDocument();
    expect(within(first).getByRole('img', { name: 'Tapa' })).toHaveAttribute('src', 'https://img.example/a.jpg');
    const second = screen.getByRole('link', { name: /Sin tapa/ });
    expect(within(second).getByText('sin año · Sin categoría')).toBeInTheDocument();
    expect(second.querySelector('[data-placeholder]')).not.toBeNull();
    expect(screen.getByText('Hay 5 discos más que coinciden y no están en esta lista.')).toBeInTheDocument();
    expect(screen.queryByText(/Uncategorized/)).not.toBeInTheDocument();
  });

  it('offers up to two ways to go on after a list, sent as ordinary messages', async () => {
    const sent = capture<{ text: string }>('/api/chat/v1/messages', (_b, call) =>
      call === 1 ? answer('Son 7.', [RECORDS]) : answer('Listo.'),
    );
    const user = await renderApp();
    await ask(user, 'techno');
    await user.click(await screen.findByRole('button', { name: 'Armar una playlist con estos' }));
    expect(await screen.findByText('Listo.')).toBeInTheDocument();
    expect(sent[1]).toEqual({ text: 'Armar una playlist con estos' });
    // an answer without records offers none
    expect(screen.queryByRole('button', { name: 'Mover estos a una carpeta' })).not.toBeInTheDocument();
  });

  it('shows a playlist as a card with one button per part', async () => {
    capture('/api/chat/v1/messages', () => answer('Armé la lista.', [PLAYLIST]));
    const user = await renderApp();
    await ask(user, 'playlist');
    expect(await screen.findByText('Noche techno')).toBeInTheDocument();
    expect(screen.getByText('3 discos · 5 videos')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Reproducir parte 1 en YouTube' })).toHaveAttribute(
      'href', 'https://www.youtube.com/watch_videos?video_ids=a,b',
    );
    expect(screen.getByRole('link', { name: 'Reproducir parte 2 en YouTube' })).toBeInTheDocument();
    expect(screen.getByText('Quedó afuera 1 disco que no tiene videos.')).toBeInTheDocument();
  });

  it('a long list shows a few rows and more only on request', async () => {
    const rows = Array.from({ length: 200 }, (_, i) => ({
      instance_id: i + 1, release_url: `https://www.discogs.com/release/${i + 1}`, title: `Disco ${i + 1}`,
      artists: ['A'], year: 2001, folder_id: 3, folder: 'Techno', thumb_url: null,
    }));
    capture('/api/chat/v1/messages', () => answer('Son 200.', [{ type: 'records', count: 200, truncated: false, rows }]));
    const user = await renderApp();
    await ask(user, 'los 2000');
    await screen.findByText('Son 200.');
    expect(screen.getAllByRole('link', { name: /Disco \d+/ })).toHaveLength(5);
    expect(screen.getByText('Mostrando 5 de 200')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Ver 20 más' }));
    expect(screen.getAllByRole('link', { name: /Disco \d+/ })).toHaveLength(25);
    expect(screen.getByText('Mostrando 25 de 200')).toBeInTheDocument();
  });

  it('a playlist in many parts shows three and the rest on request', async () => {
    const links = Array.from({ length: 17 }, (_, i) => ({
      url: `https://www.youtube.com/watch_videos?video_ids=${i}`, label: `link ${i + 1}`, video_count: 50,
    }));
    capture('/api/chat/v1/messages', () => answer('Armé la lista.', [{ ...PLAYLIST, links }]));
    const user = await renderApp();
    await ask(user, 'playlist');
    await screen.findByText('Noche techno');
    expect(screen.getAllByRole('link', { name: /Reproducir parte/ })).toHaveLength(3);
    await user.click(screen.getByRole('button', { name: 'Ver las 17 partes' }));
    expect(screen.getAllByRole('link', { name: /Reproducir parte/ })).toHaveLength(17);
    expect(screen.queryByRole('button', { name: 'Ver las 17 partes' })).not.toBeInTheDocument();
  });

  it('after a reload, a scan session sits where it happened — not at the end', async () => {
    server.use(
      http.get(api('/api/scan/v1/session'), () =>
        HttpResponse.json({
          session_id: 'x',
          entries: [{ ts: '2026-12-07T20:17:00Z', seq: 1, scan_id: 'x-1', outcome: 'added', source: 'photo', release_title: 'Giros' }],
        }),
      ),
      http.get(api('/api/chat/v1/history'), () =>
        HttpResponse.json({
          entries: [
            { kind: 'user', text: 'antes', blocks: [], at: '2026-12-07T20:10:00Z' },
            { kind: 'assistant', text: 'respuesta de antes', blocks: [], at: '2026-12-07T20:10:05Z' },
            { kind: 'user', text: 'después', blocks: [], at: '2026-12-07T20:20:00Z' },
            { kind: 'assistant', text: 'respuesta de después', blocks: [], at: '2026-12-07T20:20:09Z' },
          ],
          pending_plan: null, snapshot_state: 'complete',
        }),
      ),
    );
    await renderApp();
    await screen.findByText('respuesta de después');
    await screen.findByText('Sesión terminada');
    const order = [...document.querySelectorAll('[data-kind]')].map((el) => el.getAttribute('data-kind'));
    expect(order).toEqual(['user', 'agent', 'session', 'user', 'agent']);
  });

  it('renders the agent’s words as text, never as markup', async () => {
    capture('/api/chat/v1/messages', () => answer('<img src=x onerror=alert(1)> <b>hola</b>'));
    const user = await renderApp();
    await ask(user, 'x');
    expect(await screen.findByText('<img src=x onerror=alert(1)> <b>hola</b>')).toBeInTheDocument();
    expect(document.querySelector('main img')).toBeNull();
  });

  it('rebuilds the thread after a reload', async () => {
    server.use(
      http.get(api('/api/chat/v1/history'), () =>
        HttpResponse.json({
          entries: [
            { kind: 'user', text: 'techno', blocks: [] },
            { kind: 'assistant', text: 'Son 7.', blocks: [RECORDS] },
          ],
          pending_plan: null, snapshot_state: 'complete',
        }),
      ),
    );
    await renderApp();
    expect(await screen.findByText('Son 7.')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /Alcachofa/ })).toBeInTheDocument();
  });
});

describe('when something goes wrong', () => {
  it('an unsent message is marked on the SAME message and retried once', async () => {
    let online = false;
    const seen: string[] = [];
    server.use(
      http.post(api('/api/chat/v1/messages'), async ({ request }) => {
        if (!online) return HttpResponse.error();
        seen.push(((await request.json()) as { text: string }).text);
        return HttpResponse.json(answer('Ahora sí.'));
      }),
    );
    const user = await renderApp();
    await ask(user, 'hola');
    expect(await screen.findByText('No se envió: sin conexión')).toBeInTheDocument();
    expect(screen.getByText('hola')).toHaveAttribute('data-delivery', 'failed');

    online = true;
    await user.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByText('Ahora sí.')).toBeInTheDocument();
    expect(seen).toEqual(['hola']);
    expect(screen.getAllByText('hola')).toHaveLength(1);
    expect(screen.queryByText('No se envió: sin conexión')).not.toBeInTheDocument();
  });

  it.each([
    ['chat_busy', 409, /Todavía estoy respondiendo lo anterior/],
    ['chat_error', 502, /No pude responder esa pregunta/],
    ['section_disabled', 403, /no está habilitada/],
    ['something_new', 500, /Algo salió mal/],
  ])('%s says what happened and what to do — never a code', async (code, status, text) => {
    server.use(http.post(api('/api/chat/v1/messages'), () => apiError(status as number, code as string)));
    const user = await renderApp();
    await ask(user, 'hola');
    expect(await screen.findByText(text as RegExp)).toBeInTheDocument();
    await waitFor(() => expect(screen.queryByText('Pensando…')).not.toBeInTheDocument());
    expect(document.body.textContent).not.toContain(code as string);
    expect(document.body.textContent).not.toContain('diagnostic text');
    // the thread stays usable
    expect(screen.getByPlaceholderText('Preguntá o pedí algo…')).toBeEnabled();
  });

  it('the message field takes several lines: Shift+Enter breaks, Enter sends', async () => {
    const sent = capture<{ text: string }>('/api/chat/v1/messages', () => answer('Listo.', []));
    const user = await renderApp();
    const field = screen.getByPlaceholderText('Preguntá o pedí algo…');
    expect(field.tagName).toBe('TEXTAREA');
    await user.type(field, 'primera{Shift>}{Enter}{/Shift}segunda');
    expect(field).toHaveValue('primera\nsegunda');
    expect(sent).toHaveLength(0);
    await user.type(field, '{Enter}');
    await screen.findByText('Listo.');
    expect(sent).toEqual([{ text: 'primera\nsegunda' }]);
    expect(field).toHaveValue('');
  });

  it('on a touch screen Enter breaks the line and the button sends', async () => {
    vi.stubGlobal('matchMedia', (query: string) => ({ matches: query === '(pointer: coarse)' }));
    const sent = capture<{ text: string }>('/api/chat/v1/messages', () => answer('Listo.', []));
    const user = await renderApp();
    const field = screen.getByPlaceholderText('Preguntá o pedí algo…');
    await user.type(field, 'una{Enter}dos');
    expect(field).toHaveValue('una\ndos');
    expect(sent).toHaveLength(0);
    await user.click(screen.getByRole('button', { name: 'Enviar' }));
    await screen.findByText('Listo.');
    expect(sent).toEqual([{ text: 'una\ndos' }]);
    vi.unstubAllGlobals();
  });
});
