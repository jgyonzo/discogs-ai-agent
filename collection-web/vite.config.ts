import react from '@vitejs/plugin-react';
import { defineConfig } from 'vite';
import { VitePWA } from 'vite-plugin-pwa';
import { colors } from './src/platform/ui/tokens';

// Where the collection-agent server listens during development.
const API_TARGET = process.env.COLLECTION_WEB_API_TARGET ?? 'http://localhost:8022';

export const PWA_OPTIONS = {
  registerType: 'prompt' as const,
  injectRegister: null,
  includeAssets: ['icon-180.png', 'icon-192.png', 'icon-512.png'],
  manifest: {
    name: 'Mi colección de discos',
    short_name: 'Colección',
    lang: 'es',
    start_url: '/app/',
    scope: '/app/',
    display: 'standalone' as const,
    background_color: colors.bg,
    theme_color: colors.bg,
    icons: [
      { src: 'icon-192.png', sizes: '192x192', type: 'image/png' },
      { src: 'icon-512.png', sizes: '512x512', type: 'image/png' },
      { src: 'icon-512.png', sizes: '512x512', type: 'image/png', purpose: 'maskable' },
    ],
  },
  workbox: {
    // the shell only: no API answer and no collection data is ever cached
    globPatterns: ['**/*.{js,css,html,png,svg,webmanifest}'],
    navigateFallback: '/app/index.html',
    navigateFallbackDenylist: [/^\/api\//],
    runtimeCaching: [],
    cleanupOutdatedCaches: true,
  },
};

export default defineConfig({
  base: '/app/',
  plugins: [react(), VitePWA(PWA_OPTIONS)],
  server: {
    host: true,
    port: 5174,
    proxy: { '/api': { target: API_TARGET, changeOrigin: true } },
  },
  build: { outDir: 'dist', sourcemap: false },
});
