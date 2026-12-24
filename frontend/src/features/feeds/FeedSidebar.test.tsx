import { screen, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { Schemas } from '../../api/client';
import { candidateFeed } from '../../test/handlers';
import { renderRoute } from '../../test/render';
import { server } from '../../test/server';

const sidebar = async () => screen.findByRole('navigation', { name: 'Feeds' });

test('lists every followed feed, linked to its page', async () => {
  renderRoute('/feeds');
  const nav = await sidebar();
  expect(await within(nav).findByRole('link', { name: 'Metadata' })).toHaveAttribute('href', '/feeds/1');
  expect(within(nav).getByRole('link', { name: 'All feeds' })).toHaveAttribute('href', '/feeds');
});

test('a feed without a title shows its URL, and a paused feed says so', async () => {
  renderRoute('/feeds');
  const nav = await sidebar();
  const link = await within(nav).findByRole('link', { name: /hamel\.example\/index\.xml/ });
  expect(link).toHaveAttribute('href', '/feeds/2');
  expect(link).toHaveTextContent('paused');
});

test('All feeds is current on /, a feed is current on its page', async () => {
  const { router } = renderRoute('/feeds');
  const nav = await sidebar();
  expect(within(nav).getByRole('link', { name: 'All feeds' })).toHaveAttribute('aria-current', 'page');
  await router.navigate({ to: '/feeds/$feedId', params: { feedId: '1' }, search: { page: 2 } });
  expect(await within(nav).findByRole('link', { name: 'Metadata' })).toHaveAttribute('aria-current', 'page');
  expect(within(nav).getByRole('link', { name: 'All feeds' })).not.toHaveAttribute('aria-current');
});

test('shows a skeleton while the feeds load', async () => {
  server.use(http.get('/api/feeds', () => new Promise(() => {})));
  renderRoute('/feeds');
  expect(await screen.findByRole('status', { name: 'Loading feeds' })).toBeInTheDocument();
});

test('a failed feed list shows a retry, and the articles still load', async () => {
  server.use(http.get('/api/feeds', () => new HttpResponse(null, { status: 500 })));
  renderRoute('/feeds');
  const nav = await sidebar();
  expect(await within(nav).findByText(/Couldn't load feeds/)).toBeInTheDocument();
  expect(within(nav).getByRole('button', { name: 'Retry' })).toBeInTheDocument();
  expect(await screen.findByRole('link', { name: 'Best of metadata in 2026' })).toBeInTheDocument();
});

test('with no feeds, the sidebar says how to add one', async () => {
  server.use(http.get('/api/feeds', () => HttpResponse.json([])));
  renderRoute('/feeds');
  expect(await within(await sidebar()).findByText(/No feeds yet/)).toBeInTheDocument();
});

test('feed links keep the Top sort and drop the page', async () => {
  renderRoute('/feeds?page=2&sort=priority');
  const nav = await sidebar();
  expect(await within(nav).findByRole('link', { name: 'Metadata' })).toHaveAttribute(
    'href',
    '/feeds/1?sort=priority',
  );
  expect(within(nav).getByRole('link', { name: 'All feeds' })).toHaveAttribute(
    'href',
    '/feeds?sort=priority',
  );
});

const suggested = async () => screen.findByRole('region', { name: 'Suggested feeds' });

test('suggested feeds list in API order with their counts, linked to their pages', async () => {
  server.use(
    http.get('/api/feeds/candidates', () =>
      HttpResponse.json([
        candidateFeed,
        {
          ...candidateFeed,
          id: 4,
          title: null,
          feed_url: 'https://quiet.example/rss',
          saved: 0,
          cited_by: 1,
        },
      ] satisfies Schemas['CandidateFeedResponse'][]),
    ),
  );
  renderRoute('/feeds');
  const links = await within(await suggested()).findAllByRole('link');
  expect(links.map((a) => a.getAttribute('href'))).toEqual(['/feeds/9', '/feeds/4']);
  expect(links[0]).toHaveTextContent('Linked Blog2 saved · cited by 3');
  expect(links[1]).toHaveTextContent('quiet.example/rss0 saved · cited by 1');
});

test('suggested feeds show the first 10, and Show all expands the rest', async () => {
  const many = Array.from({ length: 12 }, (_, i) => ({ ...candidateFeed, id: 100 + i, title: `Feed ${i}` }));
  server.use(http.get('/api/feeds/candidates', () => HttpResponse.json(many)));
  renderRoute('/feeds');
  const list = await suggested();
  expect(await within(list).findAllByRole('link')).toHaveLength(10);
  await userEvent.click(screen.getByRole('button', { name: 'Show all (12)' }));
  expect(within(list).getAllByRole('link')).toHaveLength(12);
  await userEvent.click(screen.getByRole('button', { name: 'Show fewer' }));
  expect(within(list).getAllByRole('link')).toHaveLength(10);
});

test('with 10 or fewer suggested feeds there is no Show all', async () => {
  renderRoute('/feeds');
  await within(await suggested()).findAllByRole('link');
  expect(screen.queryByRole('button', { name: /Show all/ })).not.toBeInTheDocument();
});

test('suggested feeds show a skeleton while loading', async () => {
  server.use(http.get('/api/feeds/candidates', () => new Promise(() => {})));
  renderRoute('/feeds');
  expect(await screen.findByRole('status', { name: 'Loading suggested feeds' })).toBeInTheDocument();
});

test('a failed suggested feeds list shows a retry that loads it', async () => {
  let fail = true;
  server.use(
    http.get('/api/feeds/candidates', () =>
      fail ? new HttpResponse(null, { status: 500 }) : HttpResponse.json([candidateFeed]),
    ),
  );
  renderRoute('/feeds');
  const nav = await sidebar();
  expect(await within(nav).findByText(/Couldn't load suggested feeds \(500\)/)).toBeInTheDocument();
  fail = false;
  await userEvent.click(within(nav).getByRole('button', { name: 'Retry' }));
  expect(await within(await suggested()).findByRole('link', { name: /Linked Blog/ })).toBeInTheDocument();
});

test('with no suggested feeds, the sidebar says so', async () => {
  server.use(http.get('/api/feeds/candidates', () => HttpResponse.json([])));
  renderRoute('/feeds');
  expect(await within(await sidebar()).findByText(/No suggested feeds yet/)).toBeInTheDocument();
});

test('suggested feed links keep the Top sort, like followed ones', async () => {
  renderRoute('/feeds?sort=priority');
  const [link] = await within(await suggested()).findAllByRole('link');
  expect(link).toHaveAttribute('href', '/feeds/9?sort=priority');
});
