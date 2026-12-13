// Home-screen support. The app works fully without it: on a plain-HTTP
// address browsers do not allow a service worker, and that is fine.
export type Reload = () => void;

export async function registerWorker(onUpdate: (reload: Reload) => void): Promise<boolean> {
  if (!('serviceWorker' in navigator)) return false;
  try {
    const { registerSW } = await import('virtual:pwa-register');
    const update = registerSW({
      onNeedRefresh: () => onUpdate(() => void update(true)),
    });
    return true;
  } catch {
    return false;
  }
}
