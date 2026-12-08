/**
 * Keep the app exactly as tall as what is visible. On phones the on-screen
 * keyboard shrinks the visible area without resizing the page, which would
 * leave the composer underneath it.
 */
export function trackVisibleHeight(target: HTMLElement = document.documentElement): () => void {
  const viewport = window.visualViewport;
  if (!viewport) return () => {};
  const apply = () => {
    target.style.setProperty('--app-height', `${Math.round(viewport.height)}px`);
    // the browser may have scrolled the page to reveal the focused field
    if (window.scrollY !== 0) window.scrollTo(0, 0);
  };
  apply();
  viewport.addEventListener('resize', apply);
  viewport.addEventListener('scroll', apply);
  return () => {
    viewport.removeEventListener('resize', apply);
    viewport.removeEventListener('scroll', apply);
  };
}
