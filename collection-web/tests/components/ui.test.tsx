import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { Button, IconButton, LinkButton, Row, Sheet, Thumb, TOUCH_MIN } from '../../src/platform/ui';

const touch = (element: HTMLElement) =>
  element.className.includes('min-h-touch') && element.className.includes('min-w-touch');

describe('touch primitives', () => {
  it('the minimum touch size is 44 px', () => {
    expect(TOUCH_MIN).toBe(44);
  });

  it('every interactive primitive enforces the minimum size', () => {
    render(
      <>
        <Button>acción</Button>
        <IconButton label="cámara">x</IconButton>
        <LinkButton href="https://example.org/a">salir</LinkButton>
        <Row href="https://example.org/b">fila enlace</Row>
        <Row onClick={() => {}}>fila botón</Row>
      </>,
    );
    expect(touch(screen.getByRole('button', { name: 'acción' }))).toBe(true);
    expect(touch(screen.getByRole('button', { name: 'cámara' }))).toBe(true);
    expect(touch(screen.getByRole('link', { name: 'salir' }))).toBe(true);
    expect(screen.getByRole('link', { name: 'fila enlace' }).className).toContain('min-h-touch');
    expect(screen.getByRole('button', { name: 'fila botón' }).className).toContain('min-h-touch');
  });

  it('links out open in a new tab without leaking the opener', () => {
    render(
      <>
        <LinkButton href="https://example.org/a">uno</LinkButton>
        <Row href="https://example.org/b">dos</Row>
      </>,
    );
    for (const link of screen.getAllByRole('link')) {
      expect(link).toHaveAttribute('target', '_blank');
      expect(link).toHaveAttribute('rel', 'noopener noreferrer');
    }
  });

  it('an icon button always carries a label', () => {
    render(<IconButton label="Enviar">→</IconButton>);
    expect(screen.getByRole('button', { name: 'Enviar' })).toHaveAttribute('aria-label', 'Enviar');
  });

  it('a missing cover is a neutral placeholder, never a broken image', () => {
    const { container } = render(<Thumb url={null} alt="tapa" />);
    expect(container.querySelector('[data-placeholder]')).not.toBeNull();
    expect(container.querySelector('img')).toBeNull();
  });

  it('a sheet is a labelled dialog that closes', async () => {
    const onClose = vi.fn();
    render(
      <Sheet title="Otras ediciones" closeLabel="Cerrar" onClose={onClose}>
        contenido
      </Sheet>,
    );
    expect(screen.getByRole('dialog', { name: 'Otras ediciones' })).toBeInTheDocument();
    screen.getByRole('button', { name: 'Cerrar' }).click();
    expect(onClose).toHaveBeenCalled();
  });
});

import { IconLink } from '../../src/platform/ui';

describe('icon link', () => {
  it('is a labelled, full-size link that opens outside the app', () => {
    render(<IconLink href="https://example.org/x" label="Ver en Discogs">↗</IconLink>);
    const link = screen.getByRole('link', { name: 'Ver en Discogs' });
    expect(touch(link)).toBe(true);
    expect(link).toHaveAttribute('target', '_blank');
    expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  });
});
