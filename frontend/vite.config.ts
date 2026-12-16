/// <reference types="vitest/config" />
import react from '@vitejs/plugin-react';
import { defineConfig, loadEnv } from 'vite';

export default defineConfig(({ mode }) => ({
  plugins: [react()],
  server: {
    // Same origin in dev: schema paths already start with /api.
    // BLOG_AGG_API_URL lets /qa point a second dev server at its own backend.
    proxy: { '/api': loadEnv(mode, '.', 'BLOG_AGG_').BLOG_AGG_API_URL ?? 'http://localhost:8000' },
  },
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
  },
}));
