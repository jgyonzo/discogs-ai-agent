// US8: scan failures keep the flow alive.
import { screen, waitFor, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import { canRetry } from '../../src/features/scan/actions';
import { scanApi } from '../../src/features/scan/api';
import { capture, photo, renderApp, takePhoto } from '../helpers';
import { candidate, scanResult } from '../msw/fixtures';
import { api, apiError } from '../msw/handlers';
import { server } from '../msw/server';

describe('scan failures', () => {
  it('a photo that could not be read offers retry and the name search', async () => {
    server.use(http.post(api('/api/scan/v1/scan'), () => apiError(502, 'vision_unavailable')));
    const user = await renderApp();
    await takePhoto(user);
    expect(await screen.findByText(/No pude leer la foto/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Reintentar' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Escribir artista y título' })).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/vision_unavailable|diagnostic/);
  });

  // 031 US5 (FR-022/023): one card per failure, and the right advice on it
  const cards = () => [...document.querySelectorAll('section')].filter((c) => within(c).queryByRole('alert'));

  it.each([
    ['vision_unavailable', /No pude leer la foto ahora/],
    ['vision_timeout', /Leer la foto tardó demasiado/],
    ['discogs_unavailable', /Discogs no respondió/],
  ])('%s: ONE card, and the same photo goes again with one tap', async (code, wording) => {
    const upload = vi.spyOn(scanApi, 'scan');
    const sent = () => upload.mock.calls.map(([file]) => file.name);
    let call = 0;
    server.use(
      http.post(api('/api/scan/v1/scan'), () => {
        call += 1;
        return call === 1 ? apiError(502, code) : HttpResponse.json(scanResult('s-2', [candidate(101)]));
      }),
    );
    const user = await renderApp();
    await takePhoto(user, photo('etiqueta.jpg'));
    expect(await screen.findByText(wording)).toBeInTheDocument();
    expect(cards()).toHaveLength(1);
    expect(screen.getAllByRole('alert')).toHaveLength(1);
    // the ways forward are on that same card
    const card = within(cards()[0]);
    expect(card.getByRole('button', { name: 'Sacar otra foto' })).toBeInTheDocument();
    expect(card.getByRole('button', { name: 'Escribir artista y título' })).toBeInTheDocument();
    expect(card.getByRole('button', { name: 'Dejar este disco para después' })).toBeInTheDocument();

    await user.click(card.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByText('Creo que es esta edición:')).toBeInTheDocument();
    expect(sent()).toEqual(['etiqueta.jpg', 'etiqueta.jpg']); // the same photo, not a new one
    expect(upload.mock.calls[1][0]).toBe(upload.mock.calls[0][0]);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
    upload.mockRestore();
  });

  it.each([
    ['vision_unreadable', /No pude sacar texto de esa foto/],
    ['image_too_large', /La foto es demasiado pesada/],
    ['unsupported_media_type', /Eso no parece una foto/],
  ])('%s: ONE card that asks for another photo, not for the same one', async (code, wording) => {
    server.use(http.post(api('/api/scan/v1/scan'), () => apiError(code === 'image_too_large' ? 413 : 502, code)));
    const user = await renderApp();
    await takePhoto(user);
    expect(await screen.findByText(wording)).toBeInTheDocument();
    expect(cards()).toHaveLength(1);
    expect(screen.queryByRole('button', { name: 'Reintentar' })).not.toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sacar otra foto' })).toBeInTheDocument();
  });

  it('the photo is kept only while its failure is on screen', async () => {
    let call = 0;
    server.use(
      http.post(api('/api/scan/v1/scan'), () => {
        call += 1;
        return call === 1 ? apiError(502, 'vision_timeout') : HttpResponse.json(scanResult('s-2', [candidate(101)]));
      }),
    );
    const user = await renderApp();
    expect(canRetry()).toBe(false);
    await takePhoto(user);
    await screen.findByText(/tardó demasiado/);
    expect(canRetry()).toBe(true);
    await user.click(screen.getByRole('button', { name: 'Reintentar' }));
    await screen.findByText('Creo que es esta edición:');
    expect(canRetry()).toBe(false); // answered: nothing is kept
  });

  it('leaving it for later forgets the photo', async () => {
    server.use(http.post(api('/api/scan/v1/scan'), () => apiError(502, 'vision_unavailable')));
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Dejar este disco para después' }));
    expect(await screen.findByText('Listo, lo dejamos para después.')).toBeInTheDocument();
    expect(canRetry()).toBe(false);
    expect(screen.queryByRole('alert')).not.toBeInTheDocument();
  });

  it('a name search that failed is repeated as it was typed', async () => {
    const asked: string[] = [];
    server.use(
      http.post(api('/api/scan/v1/scan'), () => HttpResponse.json(scanResult('s-1', [candidate(101)]))),
      http.get(api('/api/scan/v1/search'), ({ request }) => {
        asked.push(new URL(request.url).searchParams.get('q') ?? '');
        return asked.length === 1
          ? apiError(502, 'discogs_unavailable')
          : HttpResponse.json(scanResult('s-9', [candidate(909, { title: 'Por nombre' })], { source: 'manual_search' }));
      }),
    );
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'No es este' }));
    await user.type(screen.getByPlaceholderText('O escribí artista y título…'), 'Villalobos Alcachofa{Enter}');
    await screen.findByText(/Discogs no respondió/);
    await user.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByText('Por nombre')).toBeInTheDocument();
    expect(asked).toEqual(['Villalobos Alcachofa', 'Villalobos Alcachofa']);
  });

  it('a failure in the middle of a session keeps the session open', async () => {
    let call = 0;
    server.use(
      http.post(api('/api/scan/v1/scan'), () => {
        call += 1;
        return call === 2
          ? apiError(502, 'discogs_unavailable')
          : HttpResponse.json(scanResult(`s-${call}`, [candidate(100 + call)]));
      }),
    );
    const adds = capture('/api/scan/v1/add', () => ({ status: 'added' }));
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await screen.findByText('Sesión de escaneo');
    await takePhoto(user);
    expect(await screen.findByText(/Discogs no respondió/)).toBeInTheDocument();
    expect(screen.getByText('Sesión de escaneo')).toBeInTheDocument();
    expect(screen.getByTestId('session-summary')).toHaveTextContent('1 agregado');
    // and the next scan works
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    await waitFor(() => expect(adds).toHaveLength(2));
    await waitFor(() => expect(screen.getByTestId('session-summary')).toHaveTextContent('2 agregados'));
  });

  it('no connection while scanning says so', async () => {
    server.use(http.post(api('/api/scan/v1/scan'), () => HttpResponse.error()));
    const user = await renderApp();
    await takePhoto(user);
    expect(await screen.findByText(/No hay conexión con el servidor/)).toBeInTheDocument();
  });

  it('a failed add keeps the card so it can be tried again', async () => {
    server.use(http.post(api('/api/scan/v1/scan'), () => HttpResponse.json(scanResult('s-1', [candidate(101)]))));
    const adds = capture('/api/scan/v1/add', (_b, call) =>
      call === 1 ? { status: 'failed', detail: 'Discogs said no' } : { status: 'added' },
    );
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    expect(await screen.findByText(/No pude agregar el disco/)).toBeInTheDocument();
    expect(document.body.textContent).not.toContain('Discogs said no');
    await user.click(screen.getByRole('button', { name: 'Agregar a mi colección' }));
    await screen.findByText('Sesión de escaneo');
    expect(adds).toHaveLength(2);
  });
});
