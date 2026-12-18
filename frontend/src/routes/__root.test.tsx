import { screen, within } from '@testing-library/react';
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router';
import { routeTree } from '../router';
import { renderWithProviders } from '../test/render';

test('the app shell renders the nav and the home page at /', async () => {
  const router = createRouter({ routeTree, history: createMemoryHistory({ initialEntries: ['/'] }) });
  renderWithProviders(<RouterProvider router={router} />);

  const nav = await screen.findByRole('navigation', { name: 'Main' });
  expect(nav).toHaveTextContent('Blog Aggregator');
  expect(within(nav).getByRole('link', { name: 'Feeds' })).toHaveAttribute('href', '/');
  expect(screen.getByRole('heading', { level: 1, name: 'All feeds' })).toBeInTheDocument();
});

test('unknown paths show a not-found page inside the shell', async () => {
  const router = createRouter({ routeTree, history: createMemoryHistory({ initialEntries: ['/nope'] }) });
  renderWithProviders(<RouterProvider router={router} />);

  expect(await screen.findByRole('heading', { level: 1, name: 'Page not found' })).toBeInTheDocument();
  expect(screen.getByRole('navigation', { name: 'Main' })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Back to all feeds' })).toHaveAttribute('href', '/');
});
