import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { feedKeys } from '../api/feeds';
import { candidateFeed, feeds, metadataFeed, summaries } from '../test/handlers';
import { hold } from '../test/hold';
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

test.each(['/feeds/99', '/feeds/abc', '/feeds/5'])(
  '%s, not a followed or suggested feed, says so',
  async (path) => {
    renderRoute(path);
    expect(
      await screen.findByRole('heading', { level: 1, name: "You don't follow this feed" }),
    ).toBeInTheDocument();
    expect(screen.getByRole('link', { name: 'Back to all feeds' })).toHaveAttribute('href', '/feeds');
    expect(screen.queryByRole('list', { name: 'Articles' })).not.toBeInTheDocument();
  },
);

test('a feed whose last fetch failed shows the error', async () => {
  server.use(
    http.get('/api/feeds/1', () =>
      HttpResponse.json({ ...metadataFeed, last_fetch_status: 'error', last_fetch_error: 'HTTP 503' }),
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

test('a failed feed shows a retry that loads it', async () => {
  let fail = true;
  server.use(
    http.get('/api/feeds/1', () =>
      fail ? new HttpResponse(null, { status: 500 }) : HttpResponse.json(metadataFeed),
    ),
  );
  renderRoute('/feeds/1');
  const alert = await screen.findByText(/Couldn't load the feed \(500\)/);
  fail = false;
  await userEvent.click(
    within(alert.closest('[role="alert"]') as HTMLElement).getByRole('button', { name: 'Retry' }),
  );
  expect(await screen.findByRole('heading', { level: 1, name: 'Metadata' })).toBeInTheDocument();
});

test('the feed page shows a skeleton while the feed loads', async () => {
  server.use(http.get('/api/feeds/1', () => new Promise(() => {})));
  renderRoute('/feeds/1');
  expect(await screen.findByRole('status', { name: 'Loading feed' })).toBeInTheDocument();
});

test('Refresh updates the feed’s fetch status', async () => {
  let refreshed = false;
  server.use(
    http.get('/api/feeds/1', () =>
      HttpResponse.json(
        refreshed
          ? { ...metadataFeed, last_fetch_status: 'error', last_fetch_error: 'HTTP 503' }
          : metadataFeed,
      ),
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
    http.get('/api/feeds/1', () => HttpResponse.json({ ...metadataFeed, site_url: 'javascript:alert(1)' })),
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

const removedFeed = { ...metadataFeed, id: 5, status: 'removed' } satisfies Schemas['FeedResponse'];
beforeEach(() => {
  server.use(http.get('/api/feeds/5', () => HttpResponse.json(removedFeed)));
});

const nav = () => screen.getByRole('navigation', { name: 'Feeds' });

test('a suggested feed’s page offers Follow, not Remove, and lists its articles', async () => {
  const feedIds: (string | null)[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      feedIds.push(new URL(request.url).searchParams.get('feed_id'));
      return HttpResponse.json({ items: summaries, total: 2 } satisfies Schemas['DocumentPage']);
    }),
  );
  renderRoute('/feeds/9');
  expect(await screen.findByRole('heading', { level: 1, name: 'Linked Blog' })).toBeInTheDocument();
  expect(screen.getByText('Suggested feed: not followed')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Follow feed' })).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Remove feed' })).not.toBeInTheDocument();
  await screen.findAllByRole('listitem');
  expect(feedIds).toContain('9');
});

test('a followed feed’s page offers Remove, not Follow', async () => {
  renderRoute('/feeds/1');
  await screen.findByRole('heading', { level: 1, name: 'Metadata' });
  expect(screen.getByRole('button', { name: 'Remove feed' })).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Follow feed' })).not.toBeInTheDocument();
});

test('Follow posts the feed URL, then the page offers Remove and the sidebar lists it as followed', async () => {
  let followed = false;
  const posted: unknown[] = [];
  const response = hold();
  const nowFollowed = { ...candidateFeed, status: 'active' } satisfies Schemas['FeedResponse'];
  server.use(
    http.post('/api/feeds', async ({ request }) => {
      posted.push(await request.json());
      await response.wait;
      followed = true;
      return HttpResponse.json(nowFollowed);
    }),
    http.get('/api/feeds', () => HttpResponse.json(followed ? [...feeds, nowFollowed] : feeds)),
    http.get('/api/feeds/candidates', () => HttpResponse.json(followed ? [] : [candidateFeed])),
    http.get('/api/feeds/9', () => HttpResponse.json(followed ? nowFollowed : candidateFeed)),
  );
  renderRoute('/feeds/9');
  await userEvent.click(await screen.findByRole('button', { name: 'Follow feed' }));
  expect(await screen.findByRole('button', { name: 'Following…' })).toBeDisabled();
  response.release();
  expect(await screen.findByRole('button', { name: 'Remove feed' })).toBeInTheDocument();
  expect(posted).toEqual([{ url: candidateFeed.feed_url }]);
  expect(screen.queryByText('Suggested feed: not followed')).not.toBeInTheDocument();
  await waitFor(() =>
    expect(within(nav()).queryByRole('region', { name: 'Suggested feeds' })).toHaveTextContent(
      /No suggested feeds yet/,
    ),
  );
  expect(within(nav()).getAllByRole('link', { name: 'Linked Blog' })).toHaveLength(1);
});

test('a failed Follow shows the error and keeps Follow', async () => {
  server.use(
    http.post('/api/feeds', () => HttpResponse.json({ detail: 'Fetching the URL failed' }, { status: 502 })),
  );
  renderRoute('/feeds/9');
  await userEvent.click(await screen.findByRole('button', { name: 'Follow feed' }));
  expect(await screen.findByText('Fetching the URL failed')).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Follow feed' })).toBeEnabled();
  expect(screen.queryByRole('button', { name: 'Remove feed' })).not.toBeInTheDocument();
});

test('a suggested feed’s page has no Refresh, and its empty list says to follow it', async () => {
  server.use(
    http.get('/api/documents', () =>
      HttpResponse.json({ items: [], total: 0 } satisfies Schemas['DocumentPage']),
    ),
  );
  renderRoute('/feeds/9');
  expect(
    await screen.findByText('No articles from this feed yet. Follow it to fetch them.'),
  ).toBeInTheDocument();
  expect(screen.queryByRole('button', { name: 'Refresh' })).not.toBeInTheDocument();
});

test('a failed refetch keeps the loaded feed page', async () => {
  let refreshed = false;
  server.use(
    http.get('/api/feeds/1', () =>
      refreshed ? new HttpResponse(null, { status: 500 }) : HttpResponse.json(metadataFeed),
    ),
    http.post('/api/feeds/refresh', () => {
      refreshed = true;
      return HttpResponse.json([]);
    }),
  );
  const { queryClient } = renderRoute('/feeds/1');
  await userEvent.click(await screen.findByRole('button', { name: 'Refresh' }));
  await waitFor(() => expect(queryClient.getQueryState(feedKeys.detail(1))?.status).toBe('error'));
  expect(screen.queryByText(/Couldn't load the feed/)).not.toBeInTheDocument();
  expect(screen.getByRole('heading', { level: 1, name: 'Metadata' })).toBeInTheDocument();
});

test('saving an article updates the suggested feeds’ saved counts', async () => {
  let saved = 2;
  server.use(
    http.get('/api/feeds/candidates', () => HttpResponse.json([{ ...candidateFeed, saved }])),
    http.post('/api/documents/:id/:action', () => {
      saved = 3;
      return HttpResponse.json({ ...summaries[0]!, triage: 'saved' });
    }),
  );
  renderRoute('/feeds/9');
  const suggested = await screen.findByRole('region', { name: 'Suggested feeds' });
  expect(await within(suggested).findByText('2 saved · cited by 3')).toBeInTheDocument();
  await userEvent.click((await screen.findAllByRole('button', { name: 'Save' }))[0]!);
  expect(await within(suggested).findByText('3 saved · cited by 3')).toBeInTheDocument();
});
