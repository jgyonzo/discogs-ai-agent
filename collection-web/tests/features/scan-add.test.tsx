// US1: scan a record and add it with one tap.
import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { capture, renderApp, takePhoto } from '../helpers';
import { candidate, scanResult } from '../msw/fixtures';
import { api, apiError } from '../msw/handlers';
import { server } from '../msw/server';

const OWNED = { state: 'in_collection' as const, copies: 1, added_this_session: false, reason: null };

function scanAnswers(...results: object[]) {
  let call = 0;
  server.use(
    http.post(api('/api/scan/v1/scan'), () => {
      const result = results[Math.min(call, results.length - 1)];
      call += 1;
      return result instanceof Response ? result : HttpResponse.json(result);
    }),
  );
}

describe('scan and add', () => {
  it('adds a record that is not owned with one tap after the photo', async () => {
    scanAnswers(scanResult('s-1', [candidate(101)]));
    const adds = capture<Record<string, unknown>>('/api/scan/v1/add', () => ({
      status: 'added', release_id: 101, instance_id: 9,
    }));
    const user = await renderApp();
    await takePhoto(user);

    expect(await screen.findByText('Creo que es esta edición:')).toBeInTheDocument();
    expect(screen.getByText('Artista 101 - Disco 101')).toBeInTheDocument();
    expect(screen.getByText('Coinciden el catálogo y el sello de tu foto')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Ver en Discogs' })).toHaveAttribute(
      'href', 'https://www.discogs.com/release/101',
    );
    expect(adds).toHaveLength(0); // nothing is written before the tap

    await user.click(screen.getByRole('button', { name: 'Agregar a mi colección' }));
    await screen.findByText('Sesión de escaneo');
    expect(adds).toEqual([{ scan_id: 's-1', release_id: 101, confirm_duplicate: false }]);
    expect(screen.getByTestId('session-summary')).toHaveTextContent(/^1 agregado$/);
    expect(screen.queryByText('Creo que es esta edición:')).not.toBeInTheDocument();
  });

  it('asks for a look when the server could not check the result against the photo', async () => {
    scanAnswers(scanResult('s-1', [candidate(101, { agreement: 'unverified' })]));
    const user = await renderApp();
    await takePhoto(user);

    expect(await screen.findByText('Puede ser esta edición:')).toBeInTheDocument();
    expect(screen.getByTestId('unverified')).toHaveTextContent(
      'No pude comprobarlo con tu foto. Miralo antes de agregarlo.',
    );
    expect(screen.queryByText('Creo que es esta edición:')).not.toBeInTheDocument();
    // it is still one tap away: the notice informs, it does not block
    expect(screen.getByRole('button', { name: 'Agregar a mi colección' })).toBeEnabled();
  });

  it('says nothing of the sort when the result agrees with the photo', async () => {
    scanAnswers(scanResult('s-1', [candidate(101, { agreement: 'agrees' })]));
    const user = await renderApp();
    await takePhoto(user);
    expect(await screen.findByText('Creo que es esta edición:')).toBeInTheDocument();
    expect(screen.queryByTestId('unverified')).not.toBeInTheDocument();
  });

  it('says so when every edition found is digital, and still lets it be added', async () => {
    scanAnswers(scanResult('s-1', [
      candidate(101, { digital_only: true, formats: ['File', 'MP3'] }),
      candidate(102, { digital_only: true, formats: ['File', 'FLAC'] }),
    ]));
    const user = await renderApp();
    await takePhoto(user);
    expect(await screen.findByTestId('only-digital')).toHaveTextContent(
      'Solo encontré ediciones digitales de este disco.',
    );
    expect(screen.getByRole('button', { name: 'Agregar a mi colección' })).toBeEnabled();
  });

  it('does not say it when a physical edition was found', async () => {
    scanAnswers(scanResult('s-1', [candidate(101), candidate(102, { digital_only: true })]));
    const user = await renderApp();
    await takePhoto(user);
    await screen.findByText('Creo que es esta edición:');
    expect(screen.queryByTestId('only-digital')).not.toBeInTheDocument();
  });

  it('says it is already owned BEFORE the tap and adds another copy with one tap', async () => {
    scanAnswers(scanResult('s-1', [candidate(101, { duplicate: OWNED })]));
    const adds = capture<Record<string, unknown>>('/api/scan/v1/add', () => ({ status: 'added' }));
    const user = await renderApp();
    await takePhoto(user);

    expect(await screen.findByTestId('ownership')).toHaveTextContent('Ya la tenés · 1 copia');
    await user.click(screen.getByRole('button', { name: 'Agregar otra copia' }));
    await screen.findByText(/copia extra/);
    expect(adds).toEqual([{ scan_id: 's-1', release_id: 101, confirm_duplicate: true }]);
  });

  it('never confirms a duplicate the card did not show: the server guard decides', async () => {
    scanAnswers(scanResult('s-1', [candidate(101)]));
    const adds = capture<Record<string, unknown>>('/api/scan/v1/add', (_body, call) =>
      call === 1
        ? { status: 'needs_duplicate_confirmation', duplicate: { ...OWNED, copies: 2 } }
        : { status: 'added' },
    );
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));

    expect(await screen.findByTestId('ownership')).toHaveTextContent('Ya la tenés · 2 copias');
    expect(adds).toEqual([{ scan_id: 's-1', release_id: 101, confirm_duplicate: false }]);
    await user.click(screen.getByRole('button', { name: 'Agregar otra copia' }));
    await screen.findByText('Sesión de escaneo');
    expect(adds[1]).toEqual({ scan_id: 's-1', release_id: 101, confirm_duplicate: true });
  });

  it('says so when it cannot tell whether the record is owned', async () => {
    scanAnswers(
      scanResult('s-1', [
        candidate(101, { duplicate: { state: 'unknown', copies: 0, added_this_session: false, reason: 'x' } }),
      ]),
    );
    const user = await renderApp();
    await takePhoto(user);
    expect(await screen.findByTestId('ownership')).toHaveTextContent('No pude comprobar si ya la tenés');
    expect(screen.getByRole('button', { name: 'Agregar a mi colección' })).toBeInTheDocument();
  });

  it('a search that expired says so instead of adding', async () => {
    scanAnswers(scanResult('s-1', [candidate(101)]));
    server.use(http.post(api('/api/scan/v1/add'), () => apiError(403, 'unknown_candidate')));
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar a mi colección' }));
    expect(await screen.findByText(/Esta búsqueda venció/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Agregar a mi colección' })).not.toBeInTheDocument();
  });

  it('a photo the server refuses for its size gets its own message', async () => {
    scanAnswers(apiError(413, 'image_too_large'));
    const user = await renderApp();
    await takePhoto(user);
    expect(await screen.findByText(/La foto es demasiado pesada/)).toBeInTheDocument();
    expect(screen.queryByText(/diagnostic text/)).not.toBeInTheDocument();
  });

  it('a new scan discards the result of the one in flight', async () => {
    let release: (() => void) | undefined;
    let call = 0;
    server.use(
      http.post(api('/api/scan/v1/scan'), async () => {
        call += 1;
        if (call === 1) {
          await new Promise<void>((resolve) => { release = resolve; });
          return HttpResponse.json(scanResult('s-1', [candidate(101, { title: 'El viejo' })]));
        }
        return HttpResponse.json(scanResult('s-2', [candidate(202, { title: 'El nuevo' })]));
      }),
    );
    const user = await renderApp();
    await takePhoto(user);
    await waitFor(() => expect(call).toBe(1));
    await takePhoto(user);
    expect(await screen.findByText('El nuevo')).toBeInTheDocument();
    release?.();
    await new Promise((resolve) => setTimeout(resolve, 30));
    expect(screen.queryByText('El viejo')).not.toBeInTheDocument();
    expect(screen.getAllByText('Creo que es esta edición:')).toHaveLength(1);
  });
});
