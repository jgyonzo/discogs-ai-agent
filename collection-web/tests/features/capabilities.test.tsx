// US10: sections are independent and enabled per user (SC-009).
import { screen, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { SECTION_LOADERS } from '../../src/App';
import { capture, renderApp } from '../helpers';
import { ME } from '../msw/fixtures';
import { api } from '../msw/handlers';
import { server } from '../msw/server';

const enabled = (sections: string[]) =>
  server.use(http.get(api('/api/platform/v1/me'), () => HttpResponse.json({ ...ME, sections })));

describe('per-user sections', () => {
  it('without scan: no camera, no scan suggestion, and the thread works', async () => {
    enabled(['chat', 'collection']);
    capture('/api/chat/v1/messages', () => ({ reply: 'Hola.', pending_plan: null, blocks: [] }));
    const user = await renderApp();
    await screen.findByText('Hola. ¿Qué hacemos con tu colección?');
    expect(screen.queryByRole('button', { name: 'Sacar una foto de un disco' })).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Escanear un disco' })).not.toBeInTheDocument();
    expect(screen.queryByTestId('camera-input')).not.toBeInTheDocument();
    await user.type(screen.getByPlaceholderText('Preguntá o pedí algo…'), 'hola{Enter}');
    expect(await screen.findByText('Hola.')).toBeInTheDocument();
  });

  it('without collection: no status in the header and no block in Account', async () => {
    enabled(['scan', 'chat']);
    const user = await renderApp();
    await screen.findByRole('button', { name: 'Sacar una foto de un disco' });
    expect(screen.queryByTestId('collection-status')).not.toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Abrir mi cuenta' }));
    const account = await screen.findByRole('dialog', { name: 'Cuenta' });
    expect(account.textContent).not.toMatch(/Sincronizar|Conectada/);
  });

  it('without chat: the camera remains and there is no text field to chat', async () => {
    enabled(['scan', 'collection']);
    await renderApp();
    expect(await screen.findByRole('button', { name: 'Sacar una foto de un disco' })).toBeInTheDocument();
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
    expect(screen.queryByRole('button', { name: '¿Cuántos discos tengo?' })).not.toBeInTheDocument();
  });

  it('a disabled section is not even loaded', async () => {
    enabled(['chat']);
    const loaded: string[] = [];
    const loaders = Object.fromEntries(
      Object.entries(SECTION_LOADERS).map(([id, loader]) => [
        id,
        () => {
          loaded.push(id);
          return loader!();
        },
      ]),
    );
    await renderApp({ loaders });
    expect(loaded).toEqual(['chat']);
  });

  it('a section that fails to load affects only itself, and can be retried', async () => {
    let broken = true;
    const loaders = {
      ...SECTION_LOADERS,
      scan: () => (broken ? Promise.reject(new Error('chunk')) : SECTION_LOADERS.scan!()),
    };
    capture('/api/chat/v1/messages', () => ({ reply: 'Sigo acá.', pending_plan: null, blocks: [] }));
    const user = await renderApp({ loaders });
    expect(await screen.findByText('Esta parte no está disponible ahora.')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Sacar una foto de un disco' })).not.toBeInTheDocument();
    await user.type(screen.getByPlaceholderText('Preguntá o pedí algo…'), 'hola{Enter}');
    expect(await screen.findByText('Sigo acá.')).toBeInTheDocument();
    await waitFor(() => expect(screen.getByTestId('collection-status')).toBeInTheDocument());

    broken = false;
    await user.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByRole('button', { name: 'Sacar una foto de un disco' })).toBeInTheDocument();
    expect(screen.queryByText('Esta parte no está disponible ahora.')).not.toBeInTheDocument();
  });
});
