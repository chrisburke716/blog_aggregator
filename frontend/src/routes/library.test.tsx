import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { summaries } from '../test/handlers';
import { renderRoute } from '../test/render';
import { server } from '../test/server';

const page = (items: Schemas['DocumentListItem'][], total = items.length) =>
  HttpResponse.json({ items, total } satisfies Schemas['DocumentPage']);

test('/library shows the Queue tab selected', async () => {
  renderRoute('/library');
  expect(await screen.findByRole('heading', { level: 1, name: 'Library' })).toBeInTheDocument();
  expect(screen.getByRole('tab', { name: 'Queue' })).toHaveAttribute('aria-selected', 'true');
  expect(screen.getByRole('tab', { name: 'Done' })).toHaveAttribute('aria-selected', 'false');
});

test('/library?tab=done shows the Done tab selected', async () => {
  renderRoute('/library?tab=done');
  expect(await screen.findByRole('tab', { name: 'Done' })).toHaveAttribute('aria-selected', 'true');
});

test('switching tabs puts the tab in the URL and goes back to page 1', async () => {
  server.use(http.get('/api/documents', () => page(summaries, 30)));
  const { router } = renderRoute('/library?page=2');
  await userEvent.click(await screen.findByRole('tab', { name: 'Done' }));
  await waitFor(() => expect(router.state.location.search).toEqual({ tab: 'done' }));
  await userEvent.click(screen.getByRole('tab', { name: 'Queue' }));
  await waitFor(() => expect(router.state.location.search).toEqual({}));
});

test('the nav links to Library and marks it current on both tabs', async () => {
  for (const path of ['/library', '/library?tab=done']) {
    const { unmount } = renderRoute(path);
    const nav = await screen.findByRole('navigation', { name: 'Main' });
    const link = within(nav).getByRole('link', { name: 'Library' });
    expect(link).toHaveAttribute('href', '/library');
    expect(link).toHaveAttribute('aria-current', 'page');
    expect(within(nav).getByRole('link', { name: 'Suggestions' })).not.toHaveAttribute('aria-current');
    unmount();
  }
});
