import { focusManager } from '@tanstack/react-query';
import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { delay, http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { summaries } from '../test/handlers';
import { renderRoute } from '../test/render';
import { server } from '../test/server';

const page = (items: Schemas['DocumentSummary'][], total = items.length) =>
  HttpResponse.json({ items, total } satisfies Schemas['DocumentPage']);

test('shows skeleton rows while loading', async () => {
  server.use(http.get('/api/documents', () => new Promise(() => {})));
  renderRoute('/');
  expect(await screen.findByRole('status', { name: 'Loading articles' })).toBeInTheDocument();
});

test('lists each article with its title linked to the article page, feed, date and excerpt', async () => {
  renderRoute('/');
  const first = (await screen.findAllByRole('listitem'))[0]!;
  expect(within(first).getByRole('link', { name: 'Best of metadata in 2026' })).toHaveAttribute(
    'href',
    '/articles/1',
  );
  expect(first).toHaveTextContent('Metadata');
  expect(first).toHaveTextContent('2026');
  expect(first).toHaveTextContent('A look back at the year.');
});

test('an untitled article is listed as Untitled', async () => {
  renderRoute('/');
  expect(await screen.findByRole('link', { name: 'Untitled' })).toHaveAttribute('href', '/articles/2');
});

test('an empty database says to press Refresh', async () => {
  server.use(http.get('/api/documents', () => page([])));
  renderRoute('/');
  expect(await screen.findByText(/No articles yet/)).toHaveTextContent('Refresh');
});

test('a page past the end offers the first page', async () => {
  server.use(http.get('/api/documents', () => page([], 30)));
  renderRoute('/?page=9');
  expect(await screen.findByRole('link', { name: 'Go to the first page' })).toHaveAttribute('href', '/');
});

test('page 2 asks the API for offset 25 and paging is shown only when needed', async () => {
  const offsets: string[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      offsets.push(new URL(request.url).searchParams.get('offset') ?? '');
      return page(summaries, 30);
    }),
  );
  renderRoute('/?page=2');
  expect(await screen.findByRole('navigation', { name: 'pagination navigation' })).toBeInTheDocument();
  expect(offsets).toEqual(['25']);
});

test('no paging when everything fits on one page', async () => {
  renderRoute('/');
  await screen.findAllByRole('listitem');
  expect(screen.queryByRole('navigation', { name: 'pagination navigation' })).not.toBeInTheDocument();
});

test('clicking a page number moves to that page', async () => {
  server.use(http.get('/api/documents', () => page(summaries, 30)));
  const { router } = renderRoute('/');
  await userEvent.click(await screen.findByRole('button', { name: 'Go to page 2' }));
  await waitFor(() => expect(router.state.location.search).toEqual({ page: 2 }));
});

test('an invalid page number shows the first page', async () => {
  const offsets: string[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      offsets.push(new URL(request.url).searchParams.get('offset') ?? '');
      return page(summaries);
    }),
  );
  renderRoute('/?page=abc');
  await screen.findAllByRole('listitem');
  expect(offsets).toEqual(['0']);
});

test('a load error shows an alert, and Retry before any success shows loading again', async () => {
  server.use(http.get('/api/documents', () => new HttpResponse(null, { status: 500 })));
  renderRoute('/');
  expect(await screen.findByText(/Couldn't load articles \(500\)/)).toBeInTheDocument();

  server.use(
    http.get('/api/documents', async () => {
      await delay(50); // long enough to see the retry's loading state
      return page(summaries);
    }),
  );
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('status', { name: 'Loading articles' })).toBeInTheDocument();
  expect(await screen.findAllByRole('listitem')).toHaveLength(2);
});

test('a refetch failing after a success keeps the error and shows Retrying… while it retries', async () => {
  renderRoute('/');
  await screen.findAllByRole('listitem');

  server.use(http.get('/api/documents', () => new HttpResponse(null, { status: 503 })));
  // Switching back to the tab refetches a stale query.
  act(() => {
    focusManager.setFocused(false);
    focusManager.setFocused(true);
  });
  expect(await screen.findByText(/Couldn't load articles \(503\)/)).toBeInTheDocument();

  server.use(
    http.get('/api/documents', async () => {
      await delay(50);
      return page(summaries);
    }),
  );
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('button', { name: 'Retrying…' })).toBeDisabled();
  expect(await screen.findAllByRole('listitem')).toHaveLength(2);
  focusManager.setFocused(undefined);
});
