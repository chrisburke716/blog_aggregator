import '@testing-library/jest-dom/vitest';
import { configure } from '@testing-library/react';
import { server } from './server';

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

// The first test in a file pays a cold start (route tree, MUI, first render) that blows past the 1 s default
// on a loaded machine. 3 s covers it without hiding real waits.
configure({ asyncUtilTimeout: 3000 });

// jsdom has no ResizeObserver; FeedGraph uses it to size its canvas.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
