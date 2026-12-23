import { screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { fakeDocumentsApi } from '../test/fakeDocumentsApi';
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

const SAVED = 'Best of metadata in 2026';
const saved: Schemas['DocumentListItem'] = {
  ...summaries[0]!,
  triage: 'saved',
  triaged_at: '2026-12-20T10:00:00Z',
};
const finished: Schemas['DocumentListItem'] = {
  ...summaries[1]!,
  title: 'Finished post',
  done_at: '2026-12-21T10:00:00Z',
};

const row = (title: string) => screen.getByRole('group', { name: `Actions for ${title}` });
const buttons = (title: string) =>
  within(row(title))
    .getAllByRole('button')
    .map((b) => b.textContent);

test('each tab asks for its articles in its order', async () => {
  const queries: URLSearchParams[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      queries.push(new URL(request.url).searchParams);
      return page(summaries);
    }),
  );
  renderRoute('/library');
  await screen.findAllByRole('listitem');
  await userEvent.click(screen.getByRole('tab', { name: 'Done' }));
  await waitFor(() => expect(queries).toHaveLength(2));
  const [queue, done] = queries.map((q) => Object.fromEntries(q));
  expect(queue).toMatchObject({ triage: 'saved', done: 'false', sort: 'triaged' });
  expect(done).toMatchObject({ done: 'true', sort: 'done' });
  expect(done).not.toHaveProperty('triage');
});

test('an empty Queue says how to fill it', async () => {
  server.use(http.get('/api/documents', () => page([])));
  renderRoute('/library');
  expect(
    await screen.findByText(/Nothing saved\. Save articles from Suggestions or Feeds/),
  ).toBeInTheDocument();
});

test('an empty Done tab says what shows up there', async () => {
  server.use(http.get('/api/documents', () => page([])));
  renderRoute('/library?tab=done');
  expect(await screen.findByText(/Nothing done yet\./)).toBeInTheDocument();
});

test('a failed load shows Retry', async () => {
  server.use(http.get('/api/documents', () => new HttpResponse(null, { status: 500 })));
  renderRoute('/library');
  expect(await screen.findByText(/Couldn't load articles \(500\)/)).toBeInTheDocument();
  expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument();
});

test('Queue rows offer Save and Done, Done rows only Done', async () => {
  fakeDocumentsApi([saved, finished]);
  const { unmount } = renderRoute('/library');
  await screen.findAllByRole('listitem');
  expect(buttons(SAVED)).toEqual(['Save', 'Done']);
  unmount();
  renderRoute('/library?tab=done');
  await screen.findAllByRole('listitem');
  expect(buttons('Finished post')).toEqual(['Done']);
});

test('marking a queued article done drops it, and Undo brings it back', async () => {
  const posted = fakeDocumentsApi([saved, finished]);
  renderRoute('/library');
  await screen.findAllByRole('listitem');
  await userEvent.click(within(row(SAVED)).getByRole('button', { name: 'Done' }));
  expect(await screen.findByRole('alert')).toHaveTextContent(`Marked “${SAVED}” done`);
  await waitFor(() => expect(screen.queryByRole('listitem')).not.toBeInTheDocument());
  await userEvent.click(screen.getByRole('button', { name: 'Undo' }));
  expect(await screen.findByRole('group', { name: `Actions for ${SAVED}` })).toBeInTheDocument();
  expect(posted).toEqual(['1/done', '1/undone']);
  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument());
});

test('unsaving drops the article from the queue, and Undo saves it again', async () => {
  const posted = fakeDocumentsApi([saved, finished]);
  renderRoute('/library');
  await screen.findAllByRole('listitem');
  await userEvent.click(within(row(SAVED)).getByRole('button', { name: 'Save' }));
  expect(await screen.findByRole('alert')).toHaveTextContent(`Removed “${SAVED}” from the queue`);
  await waitFor(() => expect(screen.queryByRole('listitem')).not.toBeInTheDocument());
  await userEvent.click(screen.getByRole('button', { name: 'Undo' }));
  expect(await screen.findByRole('group', { name: `Actions for ${SAVED}` })).toBeInTheDocument();
  expect(posted).toEqual(['1/unsave', '1/save']);
  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument());
});

test('undoing done drops the article from Done, and Undo marks it done again', async () => {
  const posted = fakeDocumentsApi([saved, finished]);
  renderRoute('/library?tab=done');
  await screen.findAllByRole('listitem');
  await userEvent.click(within(row('Finished post')).getByRole('button', { name: 'Done' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Marked “Finished post” not done');
  await waitFor(() => expect(screen.queryByRole('listitem')).not.toBeInTheDocument());
  await userEvent.click(screen.getByRole('button', { name: 'Undo' }));
  expect(await screen.findByRole('group', { name: 'Actions for Finished post' })).toBeInTheDocument();
  expect(posted).toEqual(['2/undone', '2/done']);
  await waitFor(() => expect(screen.queryByRole('alert')).not.toBeInTheDocument());
});
