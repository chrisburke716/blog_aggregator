import { screen, within } from '@testing-library/react';
import { renderRoute } from '../test/render';

test('the app shell renders the nav and Suggestions at /', async () => {
  renderRoute('/');

  const nav = await screen.findByRole('navigation', { name: 'Main' });
  expect(nav).toHaveTextContent('Blog Aggregator');
  expect(within(nav).getByRole('link', { name: 'Suggestions' })).toHaveAttribute('href', '/');
  expect(within(nav).getByRole('link', { name: 'Feeds' })).toHaveAttribute('href', '/feeds');
  expect(screen.getByRole('heading', { level: 1, name: 'Suggestions' })).toBeInTheDocument();
});

test('the nav marks Suggestions as current only on /', async () => {
  renderRoute('/');
  const nav = await screen.findByRole('navigation', { name: 'Main' });
  expect(within(nav).getByRole('link', { name: 'Suggestions' })).toHaveAttribute('aria-current', 'page');
  expect(within(nav).getByRole('link', { name: 'Feeds' })).not.toHaveAttribute('aria-current');
});

test('the nav marks Feeds as current on All feeds and on one feed', async () => {
  for (const path of ['/feeds', '/feeds/1']) {
    const { unmount } = renderRoute(path);
    const nav = await screen.findByRole('navigation', { name: 'Main' });
    expect(within(nav).getByRole('link', { name: 'Feeds' })).toHaveAttribute('aria-current', 'page');
    expect(within(nav).getByRole('link', { name: 'Suggestions' })).not.toHaveAttribute('aria-current');
    unmount();
  }
});

test('/feeds is the All feeds page', async () => {
  renderRoute('/feeds');
  expect(await screen.findByRole('heading', { level: 1, name: 'All feeds' })).toBeInTheDocument();
});

test('unknown paths show a not-found page inside the shell', async () => {
  renderRoute('/nope');

  expect(await screen.findByRole('heading', { level: 1, name: 'Page not found' })).toBeInTheDocument();
  expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Back to suggestions' })).toHaveAttribute('href', '/');
});
