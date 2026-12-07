// US8: scan failures keep the flow alive.
import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { capture, renderApp, takePhoto } from '../helpers';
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
    await user.click(screen.getByRole('button', { name: 'Escanear el siguiente' }));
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
