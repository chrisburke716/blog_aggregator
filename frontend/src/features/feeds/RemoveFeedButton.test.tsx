import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import { feeds, untitledFeed } from '../../test/handlers';
import { renderRoute } from '../../test/render';
import { server } from '../../test/server';

async function openRemove() {
  await userEvent.click(await screen.findByRole('button', { name: 'Remove feed' }));
  return screen.findByRole('dialog', { name: 'Stop following Metadata?' });
}

test('confirming removes the feed and returns to All feeds without it', async () => {
  let followed = feeds;
  const deleted: string[] = [];
  const documentRequests: string[] = [];
  server.use(
    http.get('/api/feeds', () => HttpResponse.json(followed)),
    http.get('/api/documents', ({ request }) => {
      documentRequests.push(new URL(request.url).searchParams.get('feed_id') ?? 'all');
      return HttpResponse.json({ items: [], total: 0 });
    }),
    http.delete('/api/feeds/:id', ({ params }) => {
      deleted.push(String(params.id));
      followed = [untitledFeed];
      return new HttpResponse(null, { status: 204 });
    }),
  );
  const { router } = renderRoute('/feeds/1');
  const dialog = await openRemove();
  expect(dialog).toHaveTextContent('adding the feed again brings them back');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove' }));

  await waitFor(() => expect(router.state.location.pathname).toBe('/feeds'));
  expect(deleted).toEqual(['1']);
  const nav = screen.getByRole('navigation', { name: 'Feeds' });
  await waitFor(() => expect(within(nav).queryByRole('link', { name: 'Metadata' })).not.toBeInTheDocument());
  // All feeds asks for the articles again, so the removed feed's articles leave the list.
  await waitFor(() => expect(documentRequests).toContain('all'));
});

test('cancelling changes nothing', async () => {
  const deleted: unknown[] = [];
  server.use(http.delete('/api/feeds/:id', () => void deleted.push(1)));
  const { router } = renderRoute('/feeds/1');
  const dialog = await openRemove();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(deleted).toEqual([]);
  expect(router.state.location.pathname).toBe('/feeds/1');
});

test('a failed remove shows the error in the dialog and keeps the feed', async () => {
  server.use(http.delete('/api/feeds/:id', () => new HttpResponse(null, { status: 500 })));
  const { router } = renderRoute('/feeds/1');
  const dialog = await openRemove();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove' }));
  expect(await within(dialog).findByText(/Couldn't remove the feed \(500\)/)).toBeInTheDocument();
  expect(router.state.location.pathname).toBe('/feeds/1');
});

test('the Remove button is disabled while removing', async () => {
  server.use(http.delete('/api/feeds/:id', () => new Promise(() => {})));
  renderRoute('/feeds/1');
  const dialog = await openRemove();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Remove' }));
  expect(await within(dialog).findByRole('button', { name: 'Removing…' })).toBeDisabled();
  expect(within(dialog).getByRole('button', { name: 'Cancel' })).toBeDisabled();
  await userEvent.keyboard('{Escape}');
  expect(screen.getByRole('dialog', { name: 'Stop following Metadata?' })).toBeInTheDocument();
});
