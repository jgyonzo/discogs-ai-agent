// US10 / FR-045: room for later designs, proven with test-only fixtures —
// no section is imported or edited here.
import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { App } from '../../src/App';
import type { ItemProps, ThreadItem } from '../../src/platform/model';
import { renderApp } from '../helpers';

function WaitingGate() {
  return <p role="status">esperando aprobación (prueba)</p>;
}
function PlatformCard({ item }: ItemProps<{ text: string }>) {
  return <p data-testid="platform-card">{item.data.text}</p>;
}

describe('extension points', () => {
  it('a gate replaces the whole thread when the platform says so', async () => {
    render(<App extensions={{ gate: (me) => (me.mode === 'local' ? <WaitingGate /> : null) }} />);
    expect(await screen.findByText('esperando aprobación (prueba)')).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: 'Abrir mi cuenta' })).not.toBeInTheDocument();
    expect(screen.queryByRole('textbox')).not.toBeInTheDocument();
  });

  it('a gate that returns nothing leaves the app as it is', async () => {
    await renderApp({ extensions: { gate: () => null } });
    expect(screen.getByPlaceholderText('Preguntá o pedí algo…')).toBeInTheDocument();
  });

  it('the platform can place its own card in the thread', async () => {
    const card: ThreadItem = { id: 'first-use', kind: 'platformCard', section: 'platform', data: { text: 'conectá Discogs (prueba)' } };
    await renderApp({
      extensions: { platformItems: [card], platformItemRenderers: { platformCard: PlatformCard } },
    });
    expect(screen.getByTestId('platform-card')).toHaveTextContent('conectá Discogs (prueba)');
    expect(screen.getByPlaceholderText('Preguntá o pedí algo…')).toBeInTheDocument();
  });

  it('the avatar can carry a mark', async () => {
    await renderApp({ extensions: { avatarIndicator: <span data-testid="dot" /> } });
    const avatar = screen.getByRole('button', { name: 'Abrir mi cuenta' });
    expect(avatar.querySelector('[data-testid="dot"]')).not.toBeNull();
  });

  it('none of them is used by default', async () => {
    await renderApp();
    expect(screen.queryByTestId('avatar-indicator')).not.toBeInTheDocument();
    expect(screen.queryByTestId('platform-card')).not.toBeInTheDocument();
  });
});
