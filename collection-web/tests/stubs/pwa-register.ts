// Stand-in for the build-time module `virtual:pwa-register`.
export function registerSW(_options?: unknown) {
  return async (_reload?: boolean) => {};
}
