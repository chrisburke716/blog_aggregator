import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { delay, http, HttpResponse } from 'msw';
import type { Schemas } from '../../api/client';
import { feeds, metadataFeed } from '../../test/handlers';
import { renderRoute } from '../../test/render';
import { server } from '../../test/server';

const newFeed: Schemas['FeedResponse'] = { ...metadataFeed, id: 3, title: 'New Blog' };

async function addFeed(url: string) {
  await userEvent.click(await screen.findByRole('button', { name: 'Add feed' }));
  const dialog = await screen.findByRole('dialog', { name: 'Add a feed' });
  await userEvent.type(within(dialog).getByLabelText('Feed or homepage URL'), url);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Add' }));
  return dialog;
}

test('adding a feed opens its page and the sidebar shows it without a reload', async () => {
  let followed = feeds;
  const posted: unknown[] = [];
  server.use(
    http.get('/api/feeds', async () => {
      if (posted.length) await delay(50);
      return HttpResponse.json(followed);
    }),
    http.post('/api/feeds', async ({ request }) => {
      posted.push(await request.json());
      followed = [...feeds, newFeed];
      return HttpResponse.json(newFeed, { status: 201 });
    }),
    http.get('/api/feeds/3', () =>
      posted.length
        ? HttpResponse.json(newFeed)
        : HttpResponse.json({ detail: 'Feed not found' }, { status: 404 }),
    ),
  );
  const { router } = renderRoute('/feeds');
  await addFeed('https://new.example');

  await waitFor(() => expect(router.state.location.pathname).toBe('/feeds/3'));
  // The page loads the feed fresh, so it never flashes "not followed".
  expect(screen.queryByText("You don't follow this feed")).not.toBeInTheDocument();
  expect(posted).toEqual([{ url: 'https://new.example' }]);
  expect(await screen.findByRole('heading', { level: 1, name: 'New Blog' })).toBeInTheDocument();
  const nav = screen.getByRole('navigation', { name: 'Feeds' });
  expect(within(nav).getByRole('link', { name: 'New Blog' })).toHaveAttribute('aria-current', 'page');
  expect(screen.queryByRole('dialog')).not.toBeInTheDocument();
  expect(await screen.findByText('Following New Blog')).toBeInTheDocument();
});

test('adding a feed already followed opens its page and says so', async () => {
  server.use(http.post('/api/feeds', () => HttpResponse.json(metadataFeed, { status: 200 })));
  const { router } = renderRoute('/feeds');
  await addFeed('https://example.com');
  await waitFor(() => expect(router.state.location.pathname).toBe('/feeds/1'));
  expect(await screen.findByText('Already following Metadata')).toBeInTheDocument();
});

test('re-adding a removed feed (200, not in the followed list) says Following, not Already following', async () => {
  const removed = { ...metadataFeed, id: 7, title: 'Simon' };
  let followed = feeds;
  server.use(
    http.get('/api/feeds', () => HttpResponse.json(followed)),
    http.post('/api/feeds', () => {
      followed = [...feeds, removed];
      return HttpResponse.json(removed, { status: 200 });
    }),
  );
  const { router } = renderRoute('/feeds');
  await addFeed('https://simonwillison.net');
  await waitFor(() => expect(router.state.location.pathname).toBe('/feeds/7'));
  expect(await screen.findByText('Following Simon')).toBeInTheDocument();
});

test('an error stays in the dialog with the URL kept', async () => {
  server.use(
    http.post('/api/feeds', () =>
      HttpResponse.json({ detail: 'No feed found at https://nope.example' }, { status: 422 }),
    ),
  );
  renderRoute('/feeds');
  const dialog = await addFeed('https://nope.example');
  expect(await within(dialog).findByText('No feed found at https://nope.example')).toBeInTheDocument();
  expect(within(dialog).getByLabelText('Feed or homepage URL')).toHaveValue('https://nope.example');
  expect(screen.getByRole('dialog', { name: 'Add a feed' })).toBeInTheDocument();
});

test('the Add button is disabled while the request is pending', async () => {
  server.use(http.post('/api/feeds', () => new Promise(() => {})));
  renderRoute('/feeds');
  const dialog = await addFeed('https://slow.example');
  expect(await within(dialog).findByRole('button', { name: 'Adding…' })).toBeDisabled();
});

test('Add is disabled until a URL is typed, and Cancel closes without adding', async () => {
  const posted: unknown[] = [];
  server.use(http.post('/api/feeds', () => void posted.push(1)));
  renderRoute('/feeds');
  await userEvent.click(await screen.findByRole('button', { name: 'Add feed' }));
  const dialog = await screen.findByRole('dialog', { name: 'Add a feed' });
  expect(within(dialog).getByRole('button', { name: 'Add' })).toBeDisabled();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  expect(posted).toEqual([]);
});

test('reopening the dialog starts empty', async () => {
  server.use(
    http.post('/api/feeds', () => HttpResponse.json({ detail: 'No feed found at x' }, { status: 422 })),
  );
  renderRoute('/feeds');
  const dialog = await addFeed('https://nope.example');
  await within(dialog).findByText('No feed found at x');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  await userEvent.click(screen.getByRole('button', { name: 'Add feed' }));
  const again = await screen.findByRole('dialog', { name: 'Add a feed' });
  expect(within(again).getByLabelText('Feed or homepage URL')).toHaveValue('');
  expect(within(again).queryByText('No feed found at x')).not.toBeInTheDocument();
});

test('a URL without a scheme reaches the API, whose message shows', async () => {
  server.use(
    http.post('/api/feeds', () =>
      HttpResponse.json(
        { detail: [{ loc: ['body', 'url'], msg: 'bad', type: 'url_parsing' }] },
        { status: 422 },
      ),
    ),
  );
  renderRoute('/feeds');
  const dialog = await addFeed('example.com');
  expect(await within(dialog).findByText('Enter an http(s) URL')).toBeInTheDocument();
});

test('the dialog cannot be closed while adding', async () => {
  server.use(http.post('/api/feeds', () => new Promise(() => {})));
  renderRoute('/feeds');
  const dialog = await addFeed('https://slow.example');
  await within(dialog).findByRole('button', { name: 'Adding…' });
  expect(within(dialog).getByRole('button', { name: 'Cancel' })).toBeDisabled();
  await userEvent.keyboard('{Escape}');
  expect(screen.getByRole('dialog', { name: 'Add a feed' })).toBeInTheDocument();
});

test('re-adding a removed feed whose page was seen opens it fresh, never "not followed"', async () => {
  let removed = true;
  server.use(
    http.get('/api/feeds/1', async () => {
      if (!removed) await delay(50);
      return HttpResponse.json({ ...metadataFeed, status: removed ? 'removed' : 'active' });
    }),
    http.post('/api/feeds', () => {
      removed = false;
      return HttpResponse.json(metadataFeed, { status: 200 });
    }),
  );
  const { router } = renderRoute('/feeds/1');
  expect(
    await screen.findByRole('heading', { level: 1, name: "You don't follow this feed" }),
  ).toBeInTheDocument();
  await router.navigate({ to: '/feeds' });
  await addFeed(metadataFeed.feed_url);
  await waitFor(() => expect(router.state.location.pathname).toBe('/feeds/1'));
  expect(screen.queryByText("You don't follow this feed")).not.toBeInTheDocument();
  expect(await screen.findByRole('heading', { level: 1, name: 'Metadata' })).toBeInTheDocument();
});
