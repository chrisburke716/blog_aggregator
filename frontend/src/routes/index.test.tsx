import { focusManager } from '@tanstack/react-query';
import { act, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { delay, http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { server } from '../test/server';
import { renderWithProviders } from '../test/render';
import { HomePage } from './index';

test('shows a placeholder while the health check loads', () => {
  renderWithProviders(<HomePage />);
  expect(screen.getByRole('status', { name: 'Checking backend' })).toBeInTheDocument();
});

test('shows backend status when healthy', async () => {
  renderWithProviders(<HomePage />);
  expect(await screen.findByText('Backend OK, database connected')).toBeInTheDocument();
});

test('shows an error with retry when unhealthy, and recovers', async () => {
  server.use(
    http.get('/api/health', () =>
      HttpResponse.json({ ok: false, database: false } satisfies Schemas['HealthResponse'], { status: 503 }),
    ),
  );
  renderWithProviders(<HomePage />);
  expect(await screen.findByText(/Backend unavailable \(503\)/)).toBeInTheDocument();

  server.use(
    http.get('/api/health', async () => {
      await delay(50); // long enough to see the retry's loading state
      return HttpResponse.json({ ok: true, database: true } satisfies Schemas['HealthResponse']);
    }),
  );
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('status', { name: 'Checking backend' })).toBeInTheDocument();
  expect(await screen.findByText('Backend OK, database connected')).toBeInTheDocument();
});

test('a refetch failing after a success keeps the error and shows Retrying… while it retries', async () => {
  renderWithProviders(<HomePage />);
  expect(await screen.findByText('Backend OK, database connected')).toBeInTheDocument();

  server.use(
    http.get('/api/health', () =>
      HttpResponse.json({ ok: false, database: false } satisfies Schemas['HealthResponse'], { status: 503 }),
    ),
  );
  // Switching back to the tab refetches a stale query.
  act(() => {
    focusManager.setFocused(false);
    focusManager.setFocused(true);
  });
  expect(await screen.findByText(/Backend unavailable \(503\)/)).toBeInTheDocument();

  server.use(
    http.get('/api/health', async () => {
      await delay(50);
      return HttpResponse.json({ ok: true, database: true } satisfies Schemas['HealthResponse']);
    }),
  );
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('button', { name: 'Retrying…' })).toBeDisabled();
  expect(await screen.findByText('Backend OK, database connected')).toBeInTheDocument();
  focusManager.setFocused(undefined);
});
