import { focusManager } from '@tanstack/react-query';
import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { fakeDocumentsApi } from '../test/fakeDocumentsApi';
import { summaries } from '../test/handlers';
import { hold } from '../test/hold';
import { renderRoute } from '../test/render';
import { server } from '../test/server';

const page = (items: Schemas['DocumentListItem'][], total = items.length) =>
  HttpResponse.json({ items, total } satisfies Schemas['DocumentPage']);

test('shows skeleton rows while loading', async () => {
  server.use(http.get('/api/documents', () => new Promise(() => {})));
  renderRoute('/feeds');
  expect(await screen.findByRole('status', { name: 'Loading articles' })).toBeInTheDocument();
});

test('lists each article with its title linked to the article page, feed, date and excerpt', async () => {
  renderRoute('/feeds');
  const first = (await screen.findAllByRole('listitem'))[0]!;
  expect(within(first).getByRole('link', { name: 'Best of metadata in 2026' })).toHaveAttribute(
    'href',
    '/articles/1',
  );
  expect(first).toHaveTextContent('Metadata');
  expect(first).toHaveTextContent('2026');
  expect(first).toHaveTextContent('A look back at the year.');
});

test('a scored article shows its top topic and score, an unscored one shows none', async () => {
  renderRoute('/feeds');
  const [scored, unscored] = await screen.findAllByRole('listitem');
  expect(scored).toHaveTextContent('LLM evals 0.86');
  expect(unscored).not.toHaveTextContent(/\d\.\d\d/);
});

test('an untitled article is listed as Untitled', async () => {
  renderRoute('/feeds');
  expect(await screen.findByRole('link', { name: 'Untitled' })).toHaveAttribute('href', '/articles/2');
});

test('an empty database says to press Refresh', async () => {
  server.use(http.get('/api/documents', () => page([])));
  renderRoute('/feeds');
  expect(await screen.findByText(/No articles yet/)).toHaveTextContent('Refresh');
});

test('a page past the end moves to the last page', async () => {
  server.use(
    http.get('/api/documents', ({ request }) =>
      new URL(request.url).searchParams.get('offset') === '25' ? page(summaries, 30) : page([], 30),
    ),
  );
  const { router } = renderRoute('/feeds?page=9&sort=priority');
  await waitFor(() => expect(router.state.location.search).toEqual({ page: 2, sort: 'priority' }));
  expect(await screen.findByRole('link', { name: 'Untitled' })).toBeInTheDocument();
});

test('page 2 asks the API for offset 25 and paging is shown only when needed', async () => {
  const offsets: string[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      offsets.push(new URL(request.url).searchParams.get('offset') ?? '');
      return page(summaries, 30);
    }),
  );
  renderRoute('/feeds?page=2');
  expect(await screen.findByRole('navigation', { name: 'pagination navigation' })).toBeInTheDocument();
  expect(offsets).toEqual(['25']);
});

test('no paging when everything fits on one page', async () => {
  renderRoute('/feeds');
  await screen.findAllByRole('listitem');
  expect(screen.queryByRole('navigation', { name: 'pagination navigation' })).not.toBeInTheDocument();
});

test('clicking a page number moves to that page', async () => {
  server.use(http.get('/api/documents', () => page(summaries, 30)));
  const { router } = renderRoute('/feeds');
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
  renderRoute('/feeds?page=abc');
  await screen.findAllByRole('listitem');
  expect(offsets).toEqual(['0']);
});

test('a load error shows an alert, and Retry before any success shows loading again', async () => {
  server.use(http.get('/api/documents', () => new HttpResponse(null, { status: 500 })));
  renderRoute('/feeds');
  expect(await screen.findByText(/Couldn't load articles \(500\)/)).toBeInTheDocument();

  const response = hold();
  server.use(
    http.get('/api/documents', async () => {
      await response.wait;
      return page(summaries);
    }),
  );
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('status', { name: 'Loading articles' })).toBeInTheDocument();
  response.release();
  expect(await screen.findAllByRole('listitem')).toHaveLength(2);
});

test('a refetch failing after a success keeps the error and shows Retrying… while it retries', async () => {
  renderRoute('/feeds');
  await screen.findAllByRole('listitem');

  server.use(http.get('/api/documents', () => new HttpResponse(null, { status: 503 })));
  // Switching back to the tab refetches a stale query.
  act(() => {
    focusManager.setFocused(false);
    focusManager.setFocused(true);
  });
  expect(await screen.findByText(/Couldn't load articles \(503\)/)).toBeInTheDocument();

  const response = hold();
  server.use(
    http.get('/api/documents', async () => {
      await response.wait;
      return page(summaries);
    }),
  );
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('button', { name: 'Retrying…' })).toBeDisabled();
  response.release();
  expect(await screen.findAllByRole('listitem')).toHaveLength(2);
  focusManager.setFocused(undefined);
});

const result = (r: Partial<Schemas['RefreshResponse']>): Schemas['RefreshResponse'] => ({
  feed_id: 1,
  feed_title: 'Metadata',
  status: 'ok',
  new: 0,
  updated: 0,
  error: null,
  ...r,
});

test('Refresh is disabled while it runs, then reloads the list on page 1 and reports new articles', async () => {
  let refreshed = false;
  const response = hold();
  server.use(
    http.post('/api/feeds/refresh', async () => {
      await response.wait;
      refreshed = true;
      return HttpResponse.json([result({ new: 2 }), result({ feed_id: 2, new: 1 })]);
    }),
    http.get('/api/documents', () =>
      refreshed ? page([{ ...summaries[0]!, id: 9, title: 'Fresh post' }], 30) : page(summaries, 30),
    ),
  );
  const { router } = renderRoute('/feeds?page=2');
  await screen.findAllByRole('listitem');

  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }));
  expect(screen.getByRole('button', { name: 'Refreshing…' })).toBeDisabled();
  response.release();

  expect(await screen.findByRole('link', { name: 'Fresh post' })).toBeInTheDocument();
  expect(router.state.location.search).toEqual({});
  expect(screen.getByRole('alert')).toHaveTextContent('3 new articles');
});

test('Refresh names each feed that failed', async () => {
  server.use(
    http.post('/api/feeds/refresh', () =>
      HttpResponse.json([
        result({ new: 1 }),
        result({ feed_id: 2, feed_title: 'Hamel', status: 'error', error: 'HTTP 503' }),
      ]),
    ),
  );
  renderRoute('/feeds');
  await screen.findAllByRole('listitem');
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }));
  const alert = await screen.findByRole('alert');
  expect(alert).toHaveTextContent('1 new article');
  expect(alert).toHaveTextContent('Failed: Hamel');
});

test('Refresh with nothing new says so', async () => {
  server.use(http.post('/api/feeds/refresh', () => HttpResponse.json([result({})])));
  renderRoute('/feeds');
  await screen.findAllByRole('listitem');
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No new articles');
});

test('a failed Refresh request shows an error and keeps the list', async () => {
  server.use(http.post('/api/feeds/refresh', () => new HttpResponse(null, { status: 500 })));
  renderRoute('/feeds');
  await screen.findAllByRole('listitem');
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Refresh failed (500)');
  expect(screen.getAllByRole('listitem')).toHaveLength(2);
  expect(screen.getByRole('button', { name: 'Refresh' })).toBeEnabled();
});

test('Refresh with no active feeds says there was nothing to refresh', async () => {
  renderRoute('/feeds');
  await screen.findAllByRole('listitem');
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('No active feeds to refresh');
});

test('the refresh message keeps its text while it closes', async () => {
  server.use(http.post('/api/feeds/refresh', () => HttpResponse.json([result({})])));
  renderRoute('/feeds');
  await screen.findAllByRole('listitem');
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }));
  const alert = await screen.findByRole('alert');
  await userEvent.click(within(alert).getByRole('button', { name: 'Close' }));
  expect(alert).toHaveTextContent('No new articles');
});

test('the list is marked busy while the next page loads', async () => {
  const response = hold();
  server.use(
    http.get('/api/documents', async ({ request }) => {
      if (new URL(request.url).searchParams.get('offset') === '25') await response.wait;
      return page(summaries, 30);
    }),
  );
  renderRoute('/feeds');
  await screen.findAllByRole('listitem');
  await userEvent.click(screen.getByRole('button', { name: 'Go to page 2' }));
  expect(screen.getByRole('list', { name: 'Articles' })).toHaveAttribute('aria-busy', 'true');
  expect(screen.getAllByRole('button', { name: 'Save' })[0]).toBeDisabled();
  response.release();
  await waitFor(() =>
    expect(screen.getByRole('list', { name: 'Articles' })).toHaveAttribute('aria-busy', 'false'),
  );
});

const sortsRequested = () => {
  const sorts: (string | null)[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      sorts.push(new URL(request.url).searchParams.get('sort'));
      return page(summaries, 30);
    }),
  );
  return sorts;
};

test('?sort=priority asks the API for priority order and shows Top pressed', async () => {
  const sorts = sortsRequested();
  renderRoute('/feeds?sort=priority');
  await screen.findAllByRole('listitem');
  expect(sorts).toEqual(['priority']);
  expect(screen.getByRole('button', { name: 'Top' })).toHaveAttribute('aria-pressed', 'true');
  expect(screen.getByRole('button', { name: 'Newest' })).toHaveAttribute('aria-pressed', 'false');
});

test('an unknown sort is Newest', async () => {
  const sorts = sortsRequested();
  renderRoute('/feeds?sort=bogus');
  await screen.findAllByRole('listitem');
  expect(sorts).toEqual([null]);
  expect(screen.getByRole('button', { name: 'Newest' })).toHaveAttribute('aria-pressed', 'true');
});

test('Top sorts by priority from page 1, and Newest goes back to the bare URL', async () => {
  const sorts = sortsRequested();
  const { router } = renderRoute('/feeds?page=2');
  await screen.findAllByRole('listitem');

  await userEvent.click(screen.getByRole('button', { name: 'Top' }));
  await waitFor(() => expect(router.state.location.search).toEqual({ sort: 'priority' }));
  await waitFor(() => expect(sorts).toContain('priority'));

  await userEvent.click(screen.getByRole('button', { name: 'Newest' }));
  await waitFor(() => expect(router.state.location.search).toEqual({}));
});

test('paging keeps the sort', async () => {
  sortsRequested();
  const { router } = renderRoute('/feeds?sort=priority');
  await userEvent.click(await screen.findByRole('button', { name: 'Go to page 2' }));
  await waitFor(() => expect(router.state.location.search).toEqual({ page: 2, sort: 'priority' }));
});

test('Refresh goes to page 1 and keeps the sort', async () => {
  server.use(http.post('/api/feeds/refresh', () => HttpResponse.json([result({})])));
  sortsRequested();
  const { router } = renderRoute('/feeds?page=2&sort=priority');
  await screen.findAllByRole('listitem');
  await userEvent.click(screen.getByRole('button', { name: 'Refresh' }));
  await screen.findByRole('alert');
  expect(router.state.location.search).toEqual({ sort: 'priority' });
});

test('in Feeds an action keeps the row, shows its new state and offers no undo', async () => {
  const posted = fakeDocumentsApi();
  renderRoute('/feeds');
  await screen.findAllByRole('listitem');
  const actions = screen.getByRole('group', { name: 'Actions for Untitled' });

  await userEvent.click(within(actions).getByRole('button', { name: 'Save' }));
  await waitFor(() =>
    expect(within(actions).getByRole('button', { name: 'Save' })).toHaveAttribute('aria-pressed', 'true'),
  );
  expect(screen.getAllByRole('listitem')).toHaveLength(2);
  expect(screen.queryByRole('button', { name: 'Undo' })).not.toBeInTheDocument();
  expect(posted).toEqual(['2/save']);
});

test('asks only for followed feeds, leaving linked articles out', async () => {
  const followed: (string | null)[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      followed.push(new URL(request.url).searchParams.get('followed'));
      return page(summaries);
    }),
  );
  renderRoute('/feeds');
  await screen.findAllByRole('listitem');
  expect(followed).toEqual(['true']);
});
