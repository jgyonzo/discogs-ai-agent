// US3: "No es este" never dead-ends.
import { screen } from '@testing-library/react';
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
const composer = () => document.querySelector('[data-composer]')!.getAttribute('data-composer');

describe('"No es este"', () => {
  async function wrongSuggestion() {
    scans((n) => scanResult(`s-${n}`, [candidate(100 + n, { title: `Foto ${n}` })]));
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'No es este' }));
    expect(await screen.findByText('¿Cómo lo buscamos?')).toBeInTheDocument();
    return user;
  }

  it('offers three ways and the composer searches by name', async () => {
    await wrongSuggestion();
    expect(screen.getByRole('button', { name: 'Sacar otra foto' })).toBeInTheDocument();
    expect(screen.getByText(/contratapa, la etiqueta o el código de barras/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Escribir artista y título' })).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Dejar este disco para después' })).toBeInTheDocument();
    expect(composer()).toBe('search');
    expect(screen.getByPlaceholderText('O escribí artista y título…')).toBeInTheDocument();
  });

  it('with a suggestion showing, what is typed goes to the chat and the suggestion stays', async () => {
    let searched = 0;
    let said = '';
    server.use(
      http.get(api('/api/scan/v1/search'), () => {
        searched += 1;
        return HttpResponse.json(scanResult('s-9', [], { source: 'manual_search' }));
      }),
      http.post(api('/api/chat/v1/messages'), async ({ request }) => {
        said = ((await request.json()) as { text: string }).text;
        return HttpResponse.json({ reply: 'Tenés 43.', pending_plan: null, blocks: [] });
      }),
    );
    scans((n) => scanResult(`s-${n}`, [candidate(100 + n, { title: `Foto ${n}` })]));
    const user = await renderApp();
    await takePhoto(user);
    await screen.findByRole('button', { name: 'No es este' });
    expect(composer()).toBe('text');
    await user.type(screen.getByPlaceholderText('Preguntá o pedí algo…'), '¿cuáles son mis discos de los 2000?{Enter}');
    expect(await screen.findByText('Tenés 43.')).toBeInTheDocument();
    expect(said).toBe('¿cuáles son mis discos de los 2000?');
    expect(searched).toBe(0);
    expect(screen.getByRole('button', { name: 'Agregar a mi colección' })).toBeInTheDocument();
  });

  it('another photo leads to a new suggestion', async () => {
    const user = await wrongSuggestion();
    await takePhoto(user);
    expect(await screen.findByText('Foto 2')).toBeInTheDocument();
    expect(screen.queryByText('¿Cómo lo buscamos?')).not.toBeInTheDocument();
  });

  it('typing artist and title searches — it never goes to the chat', async () => {
    let asked = '';
    let chatted = 0;
    server.use(
      http.get(api('/api/scan/v1/search'), ({ request }) => {
        asked = new URL(request.url).searchParams.get('q') ?? '';
        // a typed search has no photo to compare with: the server marks its
        // results "unverified" and the card must NOT ask for a look (031)
        return HttpResponse.json(
          scanResult('s-9', [candidate(909, { title: 'Por nombre', agreement: 'unverified' })], { source: 'manual_search' }),
        );
      }),
      http.post(api('/api/chat/v1/messages'), () => {
        chatted += 1;
        return HttpResponse.json({ reply: 'x', pending_plan: null, blocks: [] });
      }),
    );
    const user = await wrongSuggestion();
    await user.type(screen.getByPlaceholderText('O escribí artista y título…'), 'Ricardo Villalobos Alcachofa{Enter}');
    expect(await screen.findByText('Por nombre')).toBeInTheDocument();
    expect(asked).toBe('Ricardo Villalobos Alcachofa');
    expect(chatted).toBe(0);
    expect(screen.getByRole('button', { name: 'Agregar a mi colección' })).toBeInTheDocument();
    expect(screen.queryByTestId('unverified')).not.toBeInTheDocument();
    expect(screen.getByText('Creo que es esta edición:')).toBeInTheDocument();
  });

  it('the card’s own field searches too', async () => {
    server.use(
      http.get(api('/api/scan/v1/search'), () =>
        HttpResponse.json(scanResult('s-9', [], { source: 'manual_search', evidence_summary: { kinds: ['text'], fields: {} } })),
      ),
    );
    const user = await wrongSuggestion();
    await user.click(screen.getByRole('button', { name: 'Escribir artista y título' }));
    await user.type(screen.getByPlaceholderText('Artista y título'), 'nada{Enter}');
    expect(await screen.findByText(/no encontré el disco en Discogs/)).toBeInTheDocument();
  });

  it('"Dejar para después" skips it and says so', async () => {
    const skips = capture<Record<string, unknown>>('/api/scan/v1/skip', () => ({ status: 'skipped' }));
    const user = await wrongSuggestion();
    await user.click(screen.getByRole('button', { name: 'Dejar este disco para después' }));
    expect(await screen.findByText('Listo, lo dejamos para después.')).toBeInTheDocument();
    expect(skips).toEqual([{ scan_id: 's-1', release_id: null }]);
    expect(composer()).toBe('text');
  });

  it('a photo that could not be read says so, with the same three ways', async () => {
    scans(() => scanResult('s-1', [], { evidence_summary: { kinds: [], fields: {} } }));
    const user = await renderApp();
    await takePhoto(user);
    expect(await screen.findByText('No pude reconocer este disco. ¿Cómo lo buscamos?')).toBeInTheDocument();
    expect(screen.getByRole('button', { name: 'Sacar otra foto' })).toBeInTheDocument();
  });
});
