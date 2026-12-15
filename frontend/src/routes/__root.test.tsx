import { screen } from '@testing-library/react';
import { createMemoryHistory, createRouter, RouterProvider } from '@tanstack/react-router';
import { routeTree } from '../router';
import { renderWithProviders } from '../test/render';

test('the app shell renders the nav and the home page at /', async () => {
  const router = createRouter({ routeTree, history: createMemoryHistory({ initialEntries: ['/'] }) });
  renderWithProviders(<RouterProvider router={router} />);

  const nav = await screen.findByRole('navigation', { name: 'Main' });
  expect(nav).toHaveTextContent('Blog Aggregator');
  expect(screen.getByRole('link', { name: 'Home' })).toHaveAttribute('href', '/');
  expect(screen.getByRole('heading', { level: 1, name: 'Articles' })).toBeInTheDocument();
});
