import { screen, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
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
