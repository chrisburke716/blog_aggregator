import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { delay, http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { summaries } from '../test/handlers';
import { renderRoute } from '../test/render';
import { server } from '../test/server';

const page = (items: Schemas['DocumentListItem'][], total = items.length) =>
  HttpResponse.json({ items, total } satisfies Schemas['DocumentPage']);

test('Suggestions asks for untriaged, not done, scored articles by priority', async () => {
  const queries: URLSearchParams[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      queries.push(new URL(request.url).searchParams);
      return page(summaries);
    }),
  );
  renderRoute('/');
  expect(await screen.findAllByRole('listitem')).toHaveLength(2);
  expect(queries).toHaveLength(1);
  const q = queries[0]!;
  expect(q.get('triage')).toBe('new');
  expect(q.get('done')).toBe('false');
  expect(q.get('scored')).toBe('true');
  expect(q.get('sort')).toBe('priority');
  expect(q.get('feed_id')).toBeNull();
});

test('Suggestions shows a skeleton while loading', async () => {
  server.use(
    http.get('/api/documents', async () => {
      await delay(50);
      return page(summaries);
    }),
  );
  renderRoute('/');
  expect(await screen.findByLabelText('Loading articles')).toBeInTheDocument();
  await screen.findAllByRole('listitem');
});

test('with nothing to triage, Suggestions says so', async () => {
  server.use(http.get('/api/documents', () => page([])));
  renderRoute('/');
  expect(await screen.findByText(/Nothing to triage/)).toBeInTheDocument();
  expect(screen.queryByText(/Press Refresh/)).not.toBeInTheDocument();
});

test('a failed load shows Retry, which loads the list', async () => {
  server.use(http.get('/api/documents', () => new HttpResponse(null, { status: 500 })));
  renderRoute('/');
  expect(await screen.findByText(/Couldn't load articles \(500\)/)).toBeInTheDocument();
  server.use(http.get('/api/documents', () => page(summaries)));
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findAllByRole('listitem')).toHaveLength(2);
});

test('paging keeps the page in the URL', async () => {
  server.use(http.get('/api/documents', () => page(summaries, 30)));
  const { router } = renderRoute('/');
  await userEvent.click(await screen.findByRole('button', { name: 'Go to page 2' }));
  await waitFor(() => expect(router.state.location.search).toEqual({ page: 2 }));
});
