import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { Schemas } from '../../api/client';
import { feeds, metadataFeed } from '../../test/handlers';
import { renderRoute } from '../../test/render';
import { server } from '../../test/server';

const OPML = '<opml><body><outline xmlUrl="https://new.example/feed"/></body></opml>';
const newFeed: Schemas['FeedResponse'] = { ...metadataFeed, id: 3, title: 'New Blog' };

function row(
  url: string,
  status: Schemas['ImportStatus'],
  feed: Schemas['FeedResponse'] | null = null,
  error: string | null = null,
): Schemas['ImportResult'] {
  return { url, status, feed, error };
}

async function openDialog() {
  await userEvent.click(await screen.findByRole('button', { name: 'Import OPML' }));
  return screen.findByRole('dialog', { name: 'Import OPML' });
}

async function importFile(text = OPML) {
  const dialog = await openDialog();
  const file = new File([text], 'subs.opml', { type: 'text/x-opml' });
  await userEvent.upload(within(dialog).getByLabelText('OPML file'), file);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Import' }));
  return dialog;
}

test('importing shows the counts and each failed feed with its error', async () => {
  const posted: unknown[] = [];
  server.use(
    http.post('/api/feeds/import', async ({ request }) => {
      posted.push(await request.json());
      return HttpResponse.json([
        row('https://new.example/feed', 'added', newFeed),
        row('https://two.example/feed', 'added', { ...newFeed, id: 4 }),
        row(metadataFeed.feed_url, 'already_following', metadataFeed),
        row(
          'https://down.example/feed',
          'failed',
          null,
          'Could not fetch https://down.example/feed: HTTP 404',
        ),
      ] satisfies Schemas['ImportResult'][]);
    }),
  );
  renderRoute('/feeds');
  const dialog = await importFile();

  expect(await within(dialog).findByText('2 added, 1 already following, 1 failed')).toBeInTheDocument();
  expect(within(dialog).getByText('https://down.example/feed')).toBeInTheDocument();
  expect(within(dialog).getByText('Could not fetch https://down.example/feed: HTTP 404')).toBeInTheDocument();
  expect(posted).toEqual([{ opml: OPML }]);
});

test('the sidebar lists the newly added feeds after an import', async () => {
  let followed = feeds;
  server.use(
    http.get('/api/feeds', () => HttpResponse.json(followed)),
    http.post('/api/feeds/import', () => {
      followed = [...feeds, newFeed];
      return HttpResponse.json([row('https://new.example/feed', 'added', newFeed)]);
    }),
  );
  renderRoute('/feeds');
  const dialog = await importFile();
  await within(dialog).findByText('1 added');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());

  const nav = screen.getByRole('navigation', { name: 'Feeds' });
  expect(await within(nav).findByRole('link', { name: 'New Blog' })).toBeInTheDocument();
});

test('a file that is not OPML shows the API message and keeps the dialog open', async () => {
  server.use(
    http.post('/api/feeds/import', () => HttpResponse.json({ detail: 'Not an OPML file' }, { status: 422 })),
  );
  renderRoute('/feeds');
  const dialog = await importFile('<html></html>');
  expect(await within(dialog).findByText('Not an OPML file')).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Import' })).toBeEnabled();
});

test('a file over the size cap says so', async () => {
  server.use(
    http.post('/api/feeds/import', () =>
      HttpResponse.json(
        { detail: [{ loc: ['body', 'opml'], msg: 'too long', type: 'string_too_long' }] },
        { status: 422 },
      ),
    ),
  );
  renderRoute('/feeds');
  const dialog = await importFile();
  expect(await within(dialog).findByText('The file is over 1 MB')).toBeInTheDocument();
});

test('Import is disabled until a file is chosen', async () => {
  renderRoute('/feeds');
  const dialog = await openDialog();
  expect(within(dialog).getByRole('button', { name: 'Import' })).toBeDisabled();
});

test('the dialog says it is importing and cannot be closed meanwhile', async () => {
  server.use(http.post('/api/feeds/import', () => new Promise(() => {})));
  renderRoute('/feeds');
  const dialog = await importFile();
  expect(await within(dialog).findByRole('button', { name: 'Importing…' })).toBeDisabled();
  expect(within(dialog).getByText(/can take a few minutes/)).toBeInTheDocument();
  expect(within(dialog).getByRole('button', { name: 'Cancel' })).toBeDisabled();
  await userEvent.keyboard('{Escape}');
  expect(screen.getByRole('dialog', { name: 'Import OPML' })).toBeInTheDocument();
});

test('an import with nothing new says so', async () => {
  server.use(
    http.post('/api/feeds/import', () =>
      HttpResponse.json([
        row(metadataFeed.feed_url, 'already_following', metadataFeed),
        row('https://hamel.example/index.xml', 'already_following', feeds[1]),
      ]),
    ),
  );
  renderRoute('/feeds');
  const dialog = await importFile();
  expect(await within(dialog).findByText('Nothing new: 2 already following')).toBeInTheDocument();
});

test('the results stay readable right after closing, and reopening starts fresh', async () => {
  server.use(
    http.post('/api/feeds/import', () =>
      HttpResponse.json([row('https://new.example/feed', 'added', newFeed)]),
    ),
  );
  renderRoute('/feeds');
  const dialog = await importFile();
  await within(dialog).findByText('1 added');
  await userEvent.click(within(dialog).getByRole('button', { name: 'Close' }));
  // Still fading out: the results must not flip back to the empty form.
  expect(within(dialog).queryByLabelText('OPML file')).not.toBeInTheDocument();
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());

  const again = await openDialog();
  expect(within(again).getByLabelText('OPML file')).toBeInTheDocument();
  expect(within(again).queryByText('1 added')).not.toBeInTheDocument();
});

test('a failed import still refreshes the sidebar, since feeds before the failure were saved', async () => {
  let followed = feeds;
  server.use(
    http.get('/api/feeds', () => HttpResponse.json(followed)),
    http.post('/api/feeds/import', () => {
      followed = [...feeds, newFeed];
      return new HttpResponse(null, { status: 500 });
    }),
  );
  renderRoute('/feeds');
  const dialog = await importFile();
  expect(await within(dialog).findByText("Couldn't import the file (500)")).toBeInTheDocument();
  await userEvent.click(within(dialog).getByRole('button', { name: 'Cancel' }));
  await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument());
  const nav = screen.getByRole('navigation', { name: 'Feeds' });
  expect(await within(nav).findByRole('link', { name: 'New Blog' })).toBeInTheDocument();
});

test('a file that cannot be read shows an error instead of nothing', async () => {
  renderRoute('/feeds');
  const dialog = await openDialog();
  const file = new File(['x'], 'subs.opml');
  file.text = () => Promise.reject(new Error('NotReadableError'));
  await userEvent.upload(within(dialog).getByLabelText('OPML file'), file);
  await userEvent.click(within(dialog).getByRole('button', { name: 'Import' }));
  expect(await within(dialog).findByText('NotReadableError')).toBeInTheDocument();
});

test('the importing notice is announced', async () => {
  let release = () => {};
  server.use(
    http.post(
      '/api/feeds/import',
      () =>
        new Promise<Response>((resolve) => {
          release = () => resolve(HttpResponse.json([row('https://new.example/feed', 'added', newFeed)]));
        }),
    ),
  );
  renderRoute('/feeds');
  const dialog = await importFile();
  expect(await within(dialog).findByRole('status')).toHaveTextContent(/can take a few minutes/);
  release();
  expect(await within(dialog).findByText('1 added')).toBeInTheDocument();
});
