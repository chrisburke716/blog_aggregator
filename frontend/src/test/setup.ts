import '@testing-library/jest-dom/vitest';
import { configure } from '@testing-library/react';
import { server } from './server';

beforeAll(() => server.listen({ onUnhandledRequest: 'error' }));
afterEach(() => server.resetHandlers());
afterAll(() => server.close());

// The first test in a file pays the cold start (route tree, MUI, first render): ~3 s on a loaded machine.
configure({ asyncUtilTimeout: 3000 });

// jsdom has no ResizeObserver; FeedGraph uses it to size its canvas.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
};
