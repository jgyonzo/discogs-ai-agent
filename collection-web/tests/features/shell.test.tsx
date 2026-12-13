// US9: shell states.
import { act, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { describe, expect, it, vi } from 'vitest';
import { App } from '../../src/App';
import { ShellNotices } from '../../src/platform/shell';
import { ME } from '../msw/fixtures';
import { api } from '../msw/handlers';
import { server } from '../msw/server';

describe('shell', () => {
  it('says it cannot reach the server, shows no collection data, and retries', async () => {
    let online = false;
    server.use(
      http.get(api('/api/platform/v1/me'), () => (online ? HttpResponse.json(ME) : HttpResponse.error())),
    );
    const user = userEvent.setup();
    render(<App />);
    expect(await screen.findByText('No puedo conectarme con el servidor')).toBeInTheDocument();
    expect(screen.queryByTestId('collection-status')).not.toBeInTheDocument();
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
    online = true;
    await user.click(screen.getByRole('button', { name: 'Reintentar' }));
    expect(await screen.findByRole('button', { name: 'Abrir mi cuenta' })).toBeInTheDocument();
  });

  it('works fully when home-screen support is unavailable', async () => {
    const register = vi.fn().mockResolvedValue(false);
    render(<ShellNotices register={register} />);
    expect(register).toHaveBeenCalled();
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
  });

  it('announces a new version and applies it on request', async () => {
    const apply = vi.fn();
    const register = vi.fn(async (onUpdate: (reload: () => void) => void) => {
      onUpdate(apply);
      return true;
    });
    const user = userEvent.setup();
    render(<ShellNotices register={register} />);
    expect(await screen.findByText('Hay una versión nueva')).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'Recargar' }));
    expect(apply).toHaveBeenCalled();
  });

  it('a part of the app that no longer exists asks for a reload', async () => {
    render(<ShellNotices register={vi.fn().mockResolvedValue(false)} />);
    act(() => {
      window.dispatchEvent(new Event('vite:preloadError', { cancelable: true }));
    });
    expect(await screen.findByText('Recargá para actualizar')).toBeInTheDocument();
  });

  it('keeps nothing on the device', async () => {
    render(<App />);
    await screen.findByRole('button', { name: 'Abrir mi cuenta' });
    expect(window.sessionStorage.length).toBe(0);
    expect(document.cookie).toBe('');
  });
});
