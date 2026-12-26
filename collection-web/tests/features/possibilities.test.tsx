// 031 US4b: nothing exact was found — a list to choose from, never a suggestion.
import { screen, waitFor, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { capture, renderApp, takePhoto } from '../helpers';
import { candidate, possibilitiesResult, scanResult } from '../msw/fixtures';
import { api } from '../msw/handlers';
import { server } from '../msw/server';

const OWNED = { state: 'in_collection' as const, copies: 1, added_this_session: false, reason: null };
const RIGHT = candidate(33811686, {
  title: 'Pavel Iudin - Days Gone By', year: '2025', country: 'Germany',
  labels: ['Quality Vibe Records'], catno: 'QVR 012',
  release_page_url: 'https://www.discogs.com/release/33811686',
});
const OTHER = candidate(11950848, { title: 'Jem One - Days Gone By', labels: ['Other'], catno: 'X 1' });

function scanAnswers(...results: object[]) {
  let call = 0;
  server.use(
    http.post(api('/api/scan/v1/scan'), () => {
      const result = results[Math.min(call, results.length - 1)];
      call += 1;
      return HttpResponse.json(result);
    }),
  );
}
const rows = () => screen.getAllByTestId('possibility');
const row = (title: string) => rows().find((entry) => entry.getAttribute('aria-label') === title)!;

describe('possibilities', () => {
  it('lists what a looser search found, with what tells the entries apart, and suggests none', async () => {
    scanAnswers(possibilitiesResult('s-1', [RIGHT, OTHER]));
    const adds = capture('/api/scan/v1/add', () => ({ status: 'added' }));
    const user = await renderApp();
    await takePhoto(user);

    expect(await screen.findByText('No encontré el disco exacto. Puede ser alguno de estos:')).toBeInTheDocument();
    expect(rows().map((entry) => entry.getAttribute('aria-label'))).toEqual([
      'Pavel Iudin - Days Gone By', 'Jem One - Days Gone By',
    ]);
    const first = within(row('Pavel Iudin - Days Gone By'));
    expect(first.getByText('2025 · Germany')).toBeInTheDocument();
    expect(first.getByText('Quality Vibe Records · QVR 012 · Vinyl, 12"')).toBeInTheDocument();
    expect(first.getByRole('link', { name: 'Ver en Discogs' })).toHaveAttribute(
      'href', 'https://www.discogs.com/release/33811686',
    );
    // no suggestion: none of a suggestion's words or its one-tap button
    expect(screen.queryByText('Creo que es esta edición:')).not.toBeInTheDocument();
    expect(screen.queryByText('Puede ser esta edición:')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Agregar a mi colección' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Otras ediciones' })).not.toBeInTheDocument();
    expect(screen.getAllByRole('button', { name: 'Agregar' })).toHaveLength(2);
    expect(adds).toHaveLength(0); // nothing is written before a choice
    // and the person sees what was read, to judge the list
    const read = within(screen.getByTestId('read-values'));
    expect(read.getByText('Pavel Iuding')).toBeInTheDocument();
    expect(read.getByText('Days Gone By')).toBeInTheDocument();
  });

  it('adds the entry that was picked, through the same call as a suggestion', async () => {
    scanAnswers(possibilitiesResult('s-1', [OTHER, RIGHT]));
    const adds = capture<Record<string, unknown>>('/api/scan/v1/add', () => ({
      status: 'added', release_id: 33811686, instance_id: 9,
    }));
    const user = await renderApp();
    await takePhoto(user);
    await screen.findAllByTestId('possibility');

    await user.click(within(row('Pavel Iudin - Days Gone By')).getByRole('button', { name: 'Agregar' }));
    await screen.findByText('Sesión de escaneo');
    expect(adds).toEqual([{ scan_id: 's-1', release_id: 33811686, confirm_duplicate: false }]);
    expect(screen.getByTestId('session-summary')).toHaveTextContent(/^1 agregado$/);
    expect(screen.queryByTestId('possibility')).not.toBeInTheDocument();
  });

  it('says which entries are already owned and adds another copy only when asked', async () => {
    scanAnswers(possibilitiesResult('s-1', [candidate(301, { title: 'A - Uno', duplicate: OWNED }), candidate(302, { title: 'B - Dos' })]));
    const adds = capture<Record<string, unknown>>('/api/scan/v1/add', () => ({ status: 'added' }));
    const user = await renderApp();
    await takePhoto(user);
    await screen.findAllByTestId('possibility');

    const owned = within(row('A - Uno'));
    expect(owned.getByText('Ya la tenés · 1 copia')).toBeInTheDocument();
    expect(within(row('B - Dos')).getByRole('button', { name: 'Agregar' })).toBeInTheDocument();
    await user.click(owned.getByRole('button', { name: 'Agregar otra copia' }));
    await waitFor(() => expect(adds).toHaveLength(1));
    expect(adds[0]).toEqual({ scan_id: 's-1', release_id: 301, confirm_duplicate: true });
  });

  it('an ownership the list did not show is asked about on that entry only', async () => {
    scanAnswers(possibilitiesResult('s-1', [candidate(301, { title: 'A - Uno' }), candidate(302, { title: 'B - Dos' })]));
    const adds = capture<Record<string, unknown>>('/api/scan/v1/add', (_body, call) =>
      call === 1 ? { status: 'needs_duplicate_confirmation', duplicate: OWNED } : { status: 'added' },
    );
    const user = await renderApp();
    await takePhoto(user);
    await screen.findAllByTestId('possibility');

    await user.click(within(row('A - Uno')).getByRole('button', { name: 'Agregar' }));
    expect(await within(row('A - Uno')).findByText('Ya la tenés · 1 copia')).toBeInTheDocument();
    // the other entry was not asked about: adding it confirms nothing
    expect(within(row('B - Dos')).getByRole('button', { name: 'Agregar' })).toBeInTheDocument();
    await user.click(within(row('B - Dos')).getByRole('button', { name: 'Agregar' }));
    await waitFor(() => expect(adds).toHaveLength(2));
    expect(adds).toEqual([
      { scan_id: 's-1', release_id: 301, confirm_duplicate: false },
      { scan_id: 's-1', release_id: 302, confirm_duplicate: false },
    ]);
  });

  it('only a label was read: says so', async () => {
    scanAnswers(possibilitiesResult('s-1', [RIGHT], 'label_only', {
      evidence_summary: { kinds: ['text'], fields: { label: 'Quality Vibe Records' } },
    }));
    const user = await renderApp();
    await takePhoto(user);
    expect(await screen.findByText('Solo pude leer el sello. Discos de ese sello:')).toBeInTheDocument();
    expect(within(screen.getByTestId('read-values')).getByText('Quality Vibe Records')).toBeInTheDocument();
  });

  it('a typed name that was not found as typed: says so, without talking about a photo', async () => {
    scanAnswers(scanResult('s-1', [candidate(101)]));
    server.use(
      http.get(api('/api/scan/v1/search'), () =>
        HttpResponse.json(possibilitiesResult('s-9', [RIGHT], 'looser_search', {
          source: 'manual_search',
          evidence_summary: { kinds: ['text'], fields: { q: 'Pavel Iuding Days Gone By' } },
        })),
      ),
    );
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'No es este' }));
    await user.type(screen.getByPlaceholderText('O escribí artista y título…'), 'Pavel Iuding Days Gone By{Enter}');
    expect(await screen.findByText('No encontré ese nombre tal cual. Puede ser alguno de estos:')).toBeInTheDocument();
    expect(screen.queryByTestId('read-values')).not.toBeInTheDocument();
    expect(rows()).toHaveLength(1);
  });

  it('"Ninguno de estos" leads to the ways of searching, starting from what was read', async () => {
    scanAnswers(possibilitiesResult('s-1', [OTHER]));
    const skips = capture<Record<string, unknown>>('/api/scan/v1/skip', () => ({ status: 'skipped' }));
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Ninguno de estos' }));
    expect(await screen.findByText('¿Cómo lo buscamos?')).toBeInTheDocument();
    expect(screen.queryByTestId('possibility')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Escribir artista y título' }));
    expect(screen.getByPlaceholderText('Artista y título')).toHaveValue('Pavel Iuding Days Gone By');
    await user.click(screen.getByRole('button', { name: 'Dejar este disco para después' }));
    await waitFor(() => expect(skips).toEqual([{ scan_id: 's-1', release_id: null }]));
  });

  it('keeps each entry short: the first labels only, and "cannot tell if owned" once', async () => {
    const UNKNOWN = { state: 'unknown' as const, copies: 0, added_this_session: false, reason: 'x' };
    scanAnswers(possibilitiesResult('s-1', [
      candidate(301, {
        title: 'A - Uno', duplicate: UNKNOWN, catno: 'PAP 011',
        labels: ['Paper Recordings', 'Paper Recordings', 'Paper Recordings', 'Azuli Distribution', 'Drum Island Studio'],
        formats: ['Vinyl', '12"', '33 ⅓ RPM', 'EP'],
      }),
      candidate(302, { title: 'B - Dos', duplicate: UNKNOWN }),
    ]));
    const user = await renderApp();
    await takePhoto(user);
    await screen.findAllByTestId('possibility');
    expect(within(row('A - Uno')).getByText('Paper Recordings, Azuli Distribution · PAP 011 · Vinyl, 12"')).toBeInTheDocument();
    expect(screen.getAllByText(/No pude comprobar si ya tenés alguno/)).toHaveLength(1);
    expect(screen.queryByText(/No pude comprobar si ya la tenés/)).not.toBeInTheDocument();
  });

  it('digital entries are marked', async () => {
    scanAnswers(possibilitiesResult('s-1', [candidate(301, { title: 'A - Uno', digital_only: true }), candidate(302, { title: 'B - Dos' })]));
    const user = await renderApp();
    await takePhoto(user);
    await screen.findAllByTestId('possibility');
    expect(within(row('A - Uno')).getByText('Solo digital')).toBeInTheDocument();
    expect(within(row('B - Dos')).queryByText('Solo digital')).not.toBeInTheDocument();
  });

  it('neither a suggestion nor a list: the ways of searching', async () => {
    scanAnswers(possibilitiesResult('s-1', []));
    const user = await renderApp();
    await takePhoto(user);
    expect(await screen.findByText('Leí la foto pero no encontré el disco en Discogs. ¿Cómo lo buscamos?')).toBeInTheDocument();
    expect(screen.queryByTestId('possibility')).not.toBeInTheDocument();
  });

  it('a list that expired says so instead of offering to add', async () => {
    scanAnswers(possibilitiesResult('s-1', [RIGHT]));
    server.use(http.post(api('/api/scan/v1/add'), () =>
      HttpResponse.json({ error: { code: 'superseded', message: 'x' } }, { status: 409 })));
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Agregar' }));
    expect(await screen.findByText(/Esta búsqueda venció/)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Agregar' })).not.toBeInTheDocument();
  });
});
