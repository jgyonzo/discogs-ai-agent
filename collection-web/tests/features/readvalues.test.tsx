// 031 US4: the person sees what was read from the photo.
import { render, screen, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { ReadValues, VALUE_MAX, nameFromReading, readValues } from '../../src/features/scan/ReadValues';
import { renderApp, takePhoto } from '../helpers';
import { candidate, scanResult } from '../msw/fixtures';
import { api } from '../msw/handlers';
import { server } from '../msw/server';

const READ = {
  artist: 'Those Norwegians', title: "Da Kingue D'mazda", label: 'Paper Rec', catno: '016',
  barcode: '5060100660017', tracks: ['Uno', 'Dos'], format_hints: ['10"'],
};

function scanAnswers(result: object) {
  server.use(http.post(api('/api/scan/v1/scan'), () => HttpResponse.json(result)));
}

describe('what was read', () => {
  it('names each value in Spanish, in a fixed order, and leaves tracks and hints out', () => {
    expect(readValues(READ).map((entry) => [entry.name, entry.value])).toEqual([
      ['scan.read.artist', 'Those Norwegians'],
      ['scan.read.title', "Da Kingue D'mazda"],
      ['scan.read.label', 'Paper Rec'],
      ['scan.read.catno', '016'],
      ['scan.read.barcode', '5060100660017'],
    ]);
    render(<ReadValues evidence={READ} />);
    const box = within(screen.getByTestId('read-values'));
    for (const name of ['Artista', 'Título', 'Sello', 'Catálogo', 'Código de barras']) {
      expect(box.getByText(name)).toBeInTheDocument();
    }
    expect(box.queryByText('Uno')).not.toBeInTheDocument();
  });

  it('skips what was not read and renders nothing when nothing was', () => {
    expect(readValues({ artist: '  ', title: 'Solo título', label: null, catno: 7 })).toEqual([
      { key: 'title', name: 'scan.read.title', value: 'Solo título' },
    ]);
    expect(readValues({})).toEqual([]);
    expect(readValues(undefined)).toEqual([]);
    const { container } = render(<ReadValues evidence={{ q: 'typed name' }} />);
    expect(container).toBeEmptyDOMElement();
  });

  it('cuts a long value and shows markup as the text it is', () => {
    const long = 'x'.repeat(200);
    const [entry] = readValues({ title: long });
    expect(entry.value).toHaveLength(VALUE_MAX);
    expect(entry.value.endsWith('…')).toBe(true);
    render(<ReadValues evidence={{ title: '<img src=x onerror=alert(1)>' }} />);
    expect(screen.getByText('<img src=x onerror=alert(1)>')).toBeInTheDocument();
    expect(document.querySelector('img[src="x"]')).toBeNull();
  });

  it('a name search starts from artist and title, or from the name typed before', () => {
    expect(nameFromReading(READ)).toBe("Those Norwegians Da Kingue D'mazda");
    expect(nameFromReading({ title: 'Solo título' })).toBe('Solo título');
    expect(nameFromReading({ q: 'lo que escribí', artist: 'x' })).toBe('lo que escribí');
    expect(nameFromReading({ label: 'Perlon' })).toBe('');
    expect(nameFromReading(undefined)).toBe('');
  });

  it('on a suggestion they are one tap away, closed by default', async () => {
    scanAnswers(scanResult('s-1', [candidate(101)], { evidence_summary: { kinds: ['catno'], fields: READ } }));
    const user = await renderApp();
    await takePhoto(user);
    await screen.findByText('Creo que es esta edición:');
    expect(screen.queryByTestId('read-values')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Ver qué leí en tu foto' }));
    expect(within(screen.getByTestId('read-values')).getByText('Paper Rec')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Ocultar lo que leí' }));
    expect(screen.queryByTestId('read-values')).not.toBeInTheDocument();
  });

  it('a suggestion from a typed name has nothing read to show', async () => {
    scanAnswers(scanResult('s-1', [candidate(101)], {
      source: 'manual_search', evidence_summary: { kinds: ['text'], fields: { q: 'algo' } },
    }));
    const user = await renderApp();
    await takePhoto(user);
    await screen.findByText('Creo que es esta edición:');
    expect(screen.queryByRole('button', { name: 'Ver qué leí en tu foto' })).not.toBeInTheDocument();
  });

  it('when the record was not found they are shown open, and the name field starts from them', async () => {
    scanAnswers(scanResult('s-1', [], { evidence_summary: { kinds: ['artist_title', 'text'], fields: READ } }));
    let asked = '';
    server.use(http.get(api('/api/scan/v1/search'), ({ request }) => {
      asked = new URL(request.url).searchParams.get('q') ?? '';
      return HttpResponse.json(scanResult('s-2', [candidate(7903, { title: 'Encontrado' })], { source: 'manual_search' }));
    }));
    const user = await renderApp();
    await takePhoto(user);
    await screen.findByText('Leí la foto pero no encontré el disco en Discogs. ¿Cómo lo buscamos?');
    expect(within(screen.getByTestId('read-values')).getByText("Da Kingue D'mazda")).toBeInTheDocument();

    await user.click(screen.getByRole('button', { name: 'Escribir artista y título' }));
    const field = screen.getByPlaceholderText('Artista y título');
    expect(field).toHaveValue("Those Norwegians Da Kingue D'mazda");
    // editable: what is sent is what the person left there
    await user.clear(field);
    await user.type(field, 'Those Norwegians Kingue{Enter}');
    expect(await screen.findByText('Encontrado')).toBeInTheDocument();
    expect(asked).toBe('Those Norwegians Kingue');
  });

  it('a photo with no text says so in one line', async () => {
    scanAnswers(scanResult('s-1', [], { evidence_summary: { kinds: [], fields: {} } }));
    const user = await renderApp();
    await takePhoto(user);
    await screen.findByText('No pude reconocer este disco. ¿Cómo lo buscamos?');
    expect(screen.getByText('No pude leer ningún texto en la foto.')).toBeInTheDocument();
    expect(screen.queryByTestId('read-values')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Escribir artista y título' }));
    expect(screen.getByPlaceholderText('Artista y título')).toHaveValue('');
  });

  it('a name that found nothing can be corrected instead of typed again', async () => {
    scanAnswers(scanResult('s-1', [candidate(101)]));
    server.use(http.get(api('/api/scan/v1/search'), () =>
      HttpResponse.json(scanResult('s-9', [], {
        source: 'manual_search', evidence_summary: { kinds: ['text'], fields: { q: 'Pavel Iuding' } },
      }))));
    const user = await renderApp();
    await takePhoto(user);
    await user.click(await screen.findByRole('button', { name: 'No es este' }));
    await user.type(screen.getByPlaceholderText('O escribí artista y título…'), 'Pavel Iuding{Enter}');
    await screen.findByText(/Busqué por nombre pero no encontré/);
    expect(screen.queryByText('No pude leer ningún texto en la foto.')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Escribir artista y título' }));
    expect(screen.getByPlaceholderText('Artista y título')).toHaveValue('Pavel Iuding');
  });
});
