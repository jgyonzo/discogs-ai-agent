// US4: choose a different edition.
import { screen, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { capture, renderApp, takePhoto } from '../helpers';
import { candidate, scanResult } from '../msw/fixtures';
import { api, apiError } from '../msw/handlers';
import { server } from '../msw/server';

const SUGGESTED = candidate(101);
const ALTERNATIVE = candidate(102, { country: 'UK', catno: 'PERL 15 UK' });
const VERSIONS = [
  candidate(111, { year: '2004', labels: ['Other Label'], catno: 'OL 1', release_page_url: 'https://www.discogs.com/release/111' }),
  candidate(112, { duplicate: { state: 'in_collection', copies: 1, added_this_session: false, reason: null } }),
];

async function openSheet(versions: object | Response) {
  server.use(
    http.post(api('/api/scan/v1/scan'), () => HttpResponse.json(scanResult('s-1', [SUGGESTED, ALTERNATIVE]))),
    http.get(api('/api/scan/v1/master-versions'), () =>
      versions instanceof Response ? versions : HttpResponse.json(versions),
    ),
  );
  const user = await renderApp();
  await takePhoto(user);
  await user.click(await screen.findByRole('button', { name: 'Otras ediciones' }));
  return { user, sheet: await screen.findByRole('dialog', { name: 'Otras ediciones' }) };
}

describe('editions sheet', () => {
  it('lists the physical editions before the digital ones and says which are digital', async () => {
    const versions = [
      candidate(121, { year: '2021', digital_only: true, formats: ['File, MP3'] }),
      candidate(122, { year: '2022', formats: ['Vinyl, LP'] }),
      candidate(123, { year: '2023', digital_only: true, formats: ['File, FLAC'] }),
      candidate(124, { year: '2024', formats: ['CD'] }),
    ];
    const { sheet } = await openSheet({ scan_id: 's-1', master_id: 5001, candidates: versions, total_versions: 6 });
    await within(sheet).findByText(/2022/);
    const rows = within(sheet).getAllByRole('listitem').map((row) => row.textContent ?? '');
    const position = (year: string) => rows.findIndex((text) => text.includes(year));
    expect(rows[0]).toContain('La que te sugerí'); // the suggestion stays first
    expect(position('2022')).toBeLessThan(position('2021'));
    expect(position('2024')).toBeLessThan(position('2021'));
    expect(position('2021')).toBeLessThan(position('2023')); // each group keeps its order
    expect(within(sheet).getAllByText('Solo digital')).toHaveLength(2);
    expect(rows[position('2022')]).not.toContain('Solo digital');
  });

  it('lists editions by what differs and adds a different one', async () => {
    const adds = capture<Record<string, unknown>>('/api/scan/v1/add', () => ({ status: 'added' }));
    const { user, sheet } = await openSheet({ scan_id: 's-1', master_id: 5001, candidates: VERSIONS, total_versions: 40 });

    await within(sheet).findByText('2004 · Other Label · OL 1');
    expect(within(sheet).getByText('La que te sugerí')).toBeInTheDocument();
    expect(within(sheet).getByText('UK · PERL 15 UK')).toBeInTheDocument();
    expect(within(sheet).getByText('Sin datos que la distingan')).toBeInTheDocument();
    expect(within(sheet).getByText('Mostrando 4 de 40')).toBeInTheDocument();
    // the suggested one matches what the photo showed
    expect(within(sheet).getAllByText('coincide con tu foto').length).toBeGreaterThan(0);
    const links = within(sheet).getAllByRole('link', { name: 'Ver en Discogs' });
    expect(links.map((a) => a.getAttribute('href'))).toContain('https://www.discogs.com/release/111');

    expect(within(sheet).getByRole('link', { name: 'Ver todas las ediciones en Discogs' })).toHaveAttribute(
      'href', 'https://www.discogs.com/master/5001',
    );
    const add = within(sheet).getByRole('button', { name: 'Agregar esta edición' });
    expect(add).toBeDisabled(); // nothing chosen yet
    await user.click(within(sheet).getByRole('button', { name: /2004 · Other Label/ }));
    await user.click(within(sheet).getByRole('button', { name: 'Agregar esta edición' }));
    await screen.findByText('Sesión de escaneo');
    expect(adds).toEqual([{ scan_id: 's-1', release_id: 111, confirm_duplicate: false }]);
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });

  it('an owned edition says "otra copia" and is added with one tap', async () => {
    const adds = capture<Record<string, unknown>>('/api/scan/v1/add', () => ({ status: 'added' }));
    const { user, sheet } = await openSheet({ scan_id: 's-1', master_id: 5001, candidates: VERSIONS, total_versions: 4 });
    await user.click(await within(sheet).findByRole('button', { name: /Sin datos que la distingan/ }));
    await user.click(within(sheet).getByRole('button', { name: 'Agregar otra copia de esta edición' }));
    await screen.findByText('Sesión de escaneo');
    expect(adds[0]).toMatchObject({ release_id: 112, confirm_duplicate: true });
  });

  it('the button shows the count once it is known', async () => {
    const { user, sheet } = await openSheet({ scan_id: 's-1', master_id: 5001, candidates: VERSIONS, total_versions: 4 });
    await within(sheet).findByText('La que te sugerí');
    await within(sheet).findByText('2004 · Other Label · OL 1');
    await user.click(within(sheet).getByRole('button', { name: 'Cerrar' }));
    expect(screen.getByRole('button', { name: 'Otras ediciones (3)' })).toBeInTheDocument();
  });

  it('reopening shows the same editions without asking again', async () => {
    let asked = 0;
    server.use(
      http.post(api('/api/scan/v1/scan'), () => HttpResponse.json(scanResult('s-1', [SUGGESTED, ALTERNATIVE]))),
      // like the real server: an edition already sent is never sent again
      http.get(api('/api/scan/v1/master-versions'), () => {
        asked += 1;
        return HttpResponse.json({
          scan_id: 's-1', master_id: 5001, candidates: asked === 1 ? VERSIONS : [], total_versions: 40,
        });
      }),
    );
    const user = await renderApp();
    await takePhoto(user);
    for (let round = 0; round < 2; round += 1) {
      await user.click(await screen.findByRole('button', { name: /^Otras ediciones/ }));
      const sheet = await screen.findByRole('dialog', { name: 'Otras ediciones' });
      expect(await within(sheet).findByText('2004 · Other Label · OL 1')).toBeInTheDocument();
      expect(within(sheet).queryByText('No hay más ediciones que las que ya te mostré.')).not.toBeInTheDocument();
      await user.click(within(sheet).getByRole('button', { name: 'Cerrar' }));
      expect(screen.getByRole('button', { name: 'Otras ediciones (3)' })).toBeInTheDocument();
    }
    expect(asked).toBe(1);
  });

  it('a catalog number Discogs wrote as "none" is not shown as a difference', async () => {
    const { sheet } = await openSheet({
      scan_id: 's-1', master_id: 5001, total_versions: 3,
      candidates: [candidate(113, { country: 'Guatemala', catno: 'none' })],
    });
    expect(await within(sheet).findByText('Guatemala')).toBeInTheDocument();
  });

  it('shows the first labels once each, however many companies Discogs lists', async () => {
    const { sheet } = await openSheet({
      scan_id: 's-1', master_id: 5001, total_versions: 3,
      candidates: [candidate(114, {
        year: '2001', catno: 'PERL 15',
        labels: ['Universal, Interdisc, Universal Music Argentina S.A., Universal Music Argentina S.A., Mr. Master, Universal'],
      })],
    });
    expect(await within(sheet).findByText('2001 · Universal, Interdisc')).toBeInTheDocument();
  });

  it('says WHICH empty: all already shown vs none found', async () => {
    const shown = await openSheet({ scan_id: 's-1', master_id: 5001, candidates: [], total_versions: 2 });
    expect(await within(shown.sheet).findByText('No hay más ediciones que las que ya te mostré.')).toBeInTheDocument();
  });

  it('none found', async () => {
    const none = await openSheet({ scan_id: 's-1', master_id: 5001, candidates: [], total_versions: 0 });
    expect(await within(none.sheet).findByText('No encontré otras ediciones de este disco.')).toBeInTheDocument();
  });

  it('a Discogs failure is retryable and the card stays usable', async () => {
    const { user, sheet } = await openSheet(apiError(502, 'discogs_unavailable'));
    expect(await within(sheet).findByText('No pude traer las otras ediciones.')).toBeInTheDocument();
    expect(within(sheet).getByRole('button', { name: 'Reintentar' })).toBeInTheDocument();
    await user.click(within(sheet).getByRole('button', { name: 'Cerrar' }));
    expect(screen.getByRole('button', { name: 'Agregar a mi colección' })).toBeEnabled();
  });

  it('an expired search closes the sheet and says so', async () => {
    server.use(
      http.post(api('/api/scan/v1/scan'), () => HttpResponse.json(scanResult('s-1', [SUGGESTED, ALTERNATIVE]))),
      http.get(api('/api/scan/v1/master-versions'), () => apiError(409, 'superseded')),
    );
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'Otras ediciones' }));
    expect(await screen.findByText(/Esta búsqueda venció/)).toBeInTheDocument();
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  });
});
