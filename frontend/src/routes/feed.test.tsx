import { screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { metadataFeed, summaries } from '../test/handlers';
import { renderRoute } from '../test/render';
import { server } from '../test/server';

test('a feed page lists only that feed’s articles under its title', async () => {
  const feedIds: (string | null)[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      feedIds.push(new URL(request.url).searchParams.get('feed_id'));
      return HttpResponse.json({ items: summaries, total: 2 } satisfies Schemas['DocumentPage']);
    }),
  );
  renderRoute('/feeds/1');
  expect(await screen.findByRole('heading', { level: 1, name: 'Metadata' })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Visit site' })).toHaveAttribute('href', 'https://example.com');
  await screen.findAllByRole('listitem');
  expect(feedIds).toEqual(['1']);
});

test.each(['/feeds/99', '/feeds/abc'])('%s, not a followed feed, says so', async (path) => {
  renderRoute(path);
  expect(
    await screen.findByRole('heading', { level: 1, name: "You don't follow this feed" }),
  ).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Back to all feeds' })).toHaveAttribute('href', '/feeds');
  expect(screen.queryByRole('list', { name: 'Articles' })).not.toBeInTheDocument();
});

test('a feed whose last fetch failed shows the error', async () => {
  server.use(
    http.get('/api/feeds', () =>
      HttpResponse.json([{ ...metadataFeed, last_fetch_status: 'error', last_fetch_error: 'HTTP 503' }]),
    ),
  );
  renderRoute('/feeds/1');
  expect(await screen.findByText('Last fetch failed: HTTP 503')).toBeInTheDocument();
});

test('paging keeps the feed', async () => {
  const requests: string[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      const q = new URL(request.url).searchParams;
      requests.push(`${q.get('feed_id')}@${q.get('offset')}`);
      return HttpResponse.json({ items: summaries, total: 30 } satisfies Schemas['DocumentPage']);
    }),
  );
  const { router } = renderRoute('/feeds/1');
  await userEvent.click(await screen.findByRole('button', { name: 'Go to page 2' }));
  await waitFor(() => expect(router.state.location.href).toBe('/feeds/1?page=2'));
  await waitFor(() => expect(requests).toContain('1@25'));
});

test('a page past the end moves to the feed’s last page', async () => {
  server.use(
    http.get('/api/documents', () =>
      HttpResponse.json({ items: [], total: 30 } satisfies Schemas['DocumentPage']),
    ),
  );
  const { router } = renderRoute('/feeds/1?page=9');
  await waitFor(() => expect(router.state.location.search).toEqual({ page: 2 }));
  expect(router.state.location.pathname).toBe('/feeds/1');
});

test('a failed feed list shows a retry on the feed page', async () => {
  server.use(http.get('/api/feeds', () => new HttpResponse(null, { status: 500 })));
  renderRoute('/feeds/1');
  expect(await screen.findByText(/Couldn't load the feed \(500\)/)).toBeInTheDocument();
});

test('the feed page shows a skeleton while the feeds load', async () => {
  server.use(http.get('/api/feeds', () => new Promise(() => {})));
  renderRoute('/feeds/1');
  expect(await screen.findByRole('status', { name: 'Loading feed' })).toBeInTheDocument();
});

test('Refresh updates the feed’s fetch status', async () => {
  let refreshed = false;
  server.use(
    http.get('/api/feeds', () =>
      HttpResponse.json([
        refreshed
          ? { ...metadataFeed, last_fetch_status: 'error', last_fetch_error: 'HTTP 503' }
          : metadataFeed,
      ]),
    ),
    http.post('/api/feeds/refresh', () => {
      refreshed = true;
      return HttpResponse.json([]);
    }),
  );
  renderRoute('/feeds/1');
  await userEvent.click(await screen.findByRole('button', { name: 'Refresh' }));
  expect(await screen.findByText('Last fetch failed: HTTP 503')).toBeInTheDocument();
});

test('a site URL that isn’t http(s) gets no link', async () => {
  server.use(
    http.get('/api/feeds', () => HttpResponse.json([{ ...metadataFeed, site_url: 'javascript:alert(1)' }])),
  );
  renderRoute('/feeds/1');
  await screen.findByRole('heading', { level: 1, name: 'Metadata' });
  expect(screen.queryByRole('link', { name: 'Visit site' })).not.toBeInTheDocument();
});

test('a feed page sorts by priority with Top, keeping the feed', async () => {
  const requests: string[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      const q = new URL(request.url).searchParams;
      requests.push(`${q.get('feed_id')}:${q.get('sort')}`);
      return HttpResponse.json({ items: summaries, total: 2 } satisfies Schemas['DocumentPage']);
    }),
  );
  const { router } = renderRoute('/feeds/1');
  await userEvent.click(await screen.findByRole('button', { name: 'Top' }));
  await waitFor(() => expect(router.state.location.href).toBe('/feeds/1?sort=priority'));
  await waitFor(() => expect(requests).toContain('1:priority'));
});
