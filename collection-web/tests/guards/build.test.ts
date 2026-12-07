// @vitest-environment node
// Home-screen support caches the shell only — never an API answer.
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { describe, expect, it } from 'vitest';
import { PWA_OPTIONS } from '../../vite.config';
import { ROOT, walk } from './files';

describe('service worker configuration', () => {
  it('has no runtime caching and never falls back for API addresses', () => {
    expect(PWA_OPTIONS.workbox.runtimeCaching).toEqual([]);
    expect(PWA_OPTIONS.workbox.navigateFallbackDenylist.some((rule) => rule.test('/api/chat/v1/history'))).toBe(true);
    expect(PWA_OPTIONS.workbox.navigateFallback).toBe('/app/index.html');
    expect(PWA_OPTIONS.registerType).toBe('prompt');
  });

  it('installs under /app/ as a standalone app', () => {
    expect(PWA_OPTIONS.manifest).toMatchObject({ start_url: '/app/', scope: '/app/', display: 'standalone' });
    expect(PWA_OPTIONS.manifest.icons.length).toBeGreaterThanOrEqual(2);
  });

  const dist = join(ROOT, 'dist');
  it.skipIf(!existsSync(dist))('the built output caches no API route and holds no secret', () => {
    const files = walk(dist).filter((path) => /\.(js|html|webmanifest)$/.test(path));
    const worker = files.find((path) => path.endsWith('sw.js'));
    expect(worker).toBeDefined();
    const text = readFileSync(worker!, 'utf8');
    expect(text).not.toMatch(/registerRoute\([^)]*\/api\//);
    expect(text).not.toMatch(/NetworkFirst|StaleWhileRevalidate|CacheFirst/);
    for (const path of files) {
      const body = readFileSync(path, 'utf8');
      expect(body, path).not.toMatch(/sk-[A-Za-z0-9]{20,}|DISCOGS_USER_TOKEN|OPENAI_API_KEY|LANGSMITH_API_KEY/);
    }
  });
});
