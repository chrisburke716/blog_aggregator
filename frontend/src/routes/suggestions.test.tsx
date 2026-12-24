import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { fakeDocumentsApi } from '../test/fakeDocumentsApi';
import { summaries } from '../test/handlers';
import { hold } from '../test/hold';
import { renderRoute } from '../test/render';
import { server } from '../test/server';

const page = (items: Schemas['DocumentListItem'][], total = items.length) =>
  HttpResponse.json({ items, total } satisfies Schemas['DocumentPage']);

test('Suggestions asks for untriaged, not done, scored articles by priority', async () => {
  const queries: URLSearchParams[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      queries.push(new URL(request.url).searchParams);
      return page(summaries);
    }),
  );
  renderRoute('/');
  expect(await screen.findAllByRole('listitem')).toHaveLength(2);
  expect(queries).toHaveLength(1);
  const q = queries[0]!;
  expect(q.get('triage')).toBe('new');
  expect(q.get('done')).toBe('false');
  expect(q.get('scored')).toBe('true');
  expect(q.get('sort')).toBe('priority');
  expect(q.get('feed_id')).toBeNull();
});

test('Suggestions shows a skeleton while loading', async () => {
  const response = hold();
  server.use(
    http.get('/api/documents', async () => {
      await response.wait;
      return page(summaries);
    }),
  );
  renderRoute('/');
  expect(await screen.findByLabelText('Loading articles')).toBeInTheDocument();
  response.release();
  await screen.findAllByRole('listitem');
});

test('with nothing to triage, Suggestions says so', async () => {
  server.use(http.get('/api/documents', () => page([])));
  renderRoute('/');
  expect(await screen.findByText(/Nothing to triage/)).toBeInTheDocument();
  expect(screen.queryByText(/Press Refresh/)).not.toBeInTheDocument();
});

test('a failed load shows Retry, which loads the list', async () => {
  server.use(http.get('/api/documents', () => new HttpResponse(null, { status: 500 })));
  renderRoute('/');
  expect(await screen.findByText(/Couldn't load articles \(500\)/)).toBeInTheDocument();
  server.use(http.get('/api/documents', () => page(summaries)));
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findAllByRole('listitem')).toHaveLength(2);
});

test('paging keeps the page in the URL', async () => {
  server.use(http.get('/api/documents', () => page(summaries, 30)));
  const { router } = renderRoute('/');
  await userEvent.click(await screen.findByRole('button', { name: 'Go to page 2' }));
  await waitFor(() => expect(router.state.location.search).toEqual({ page: 2 }));
});

const row = (title: string) => screen.getByRole('group', { name: `Actions for ${title}` });

test('dismissing removes the row, and Undo brings it back', async () => {
  const posted = fakeDocumentsApi();
  renderRoute('/');
  await screen.findAllByRole('listitem');

  await userEvent.click(within(row('Best of metadata in 2026')).getByRole('button', { name: 'Dismiss' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('Dismissed “Best of metadata in 2026”');
  expect(screen.getAllByRole('listitem')).toHaveLength(1);

  await userEvent.click(screen.getByRole('button', { name: 'Undo' }));
  await waitFor(() => expect(screen.getAllByRole('listitem')).toHaveLength(2));
  expect(posted).toEqual(['1/dismiss', '1/undismiss']);
});

test.each([
  ['Save', 'Saved “Untitled”', ['2/save', '2/unsave']],
  ['Done', 'Marked “Untitled” done', ['2/done', '2/undone']],
])('%s removes the row and Undo reverses it', async (button, text, expected) => {
  const posted = fakeDocumentsApi();
  renderRoute('/');
  await screen.findAllByRole('listitem');
  await userEvent.click(within(row('Untitled')).getByRole('button', { name: button }));
  expect(await screen.findByRole('alert')).toHaveTextContent(text);
  await waitFor(() => expect(screen.getAllByRole('listitem')).toHaveLength(1));
  await userEvent.click(screen.getByRole('button', { name: 'Undo' }));
  await waitFor(() => expect(screen.getAllByRole('listitem')).toHaveLength(2));
  expect(posted).toEqual(expected);
});

test('the undo message keeps its text while it closes', async () => {
  fakeDocumentsApi();
  renderRoute('/');
  await screen.findAllByRole('listitem');
  await userEvent.click(within(row('Untitled')).getByRole('button', { name: 'Save' }));
  const alert = await screen.findByRole('alert');
  // With Undo in its action slot the Alert has no close button; Escape and the timeout close it.
  await userEvent.keyboard('{Escape}');
  expect(alert).toHaveTextContent('Saved “Untitled”');
});

test('a refused action shows the server message and keeps the row', async () => {
  server.use(
    http.post('/api/documents/:id/:action', () =>
      HttpResponse.json({ detail: "Can't save a dismissed article" }, { status: 409 }),
    ),
  );
  renderRoute('/');
  await screen.findAllByRole('listitem');
  await userEvent.click(within(row('Untitled')).getByRole('button', { name: 'Save' }));
  const alert = await screen.findByRole('alert');
  expect(alert).toHaveTextContent("Can't save a dismissed article");
  expect(within(alert).queryByRole('button', { name: 'Undo' })).not.toBeInTheDocument();
  expect(screen.getAllByRole('listitem')).toHaveLength(2);
});

test('Undo sends the reverse move once, even when clicked twice', async () => {
  const posted = fakeDocumentsApi();
  renderRoute('/');
  await screen.findAllByRole('listitem');
  await userEvent.click(within(row('Untitled')).getByRole('button', { name: 'Dismiss' }));
  const undo = await screen.findByRole('button', { name: 'Undo' });
  await userEvent.dblClick(undo);
  await waitFor(() => expect(screen.getAllByRole('listitem')).toHaveLength(2));
  expect(posted).toEqual(['2/dismiss', '2/undismiss']);
  expect(screen.queryByText(/Can't|Couldn't/)).not.toBeInTheDocument();
});

test('a click elsewhere on the page keeps the undo message open', async () => {
  fakeDocumentsApi();
  renderRoute('/');
  await screen.findAllByRole('listitem');
  await userEvent.click(within(row('Untitled')).getByRole('button', { name: 'Dismiss' }));
  await screen.findByRole('button', { name: 'Undo' });
  await userEvent.click(screen.getByRole('heading', { level: 1, name: 'Suggestions' }));
  await new Promise((r) => setTimeout(r, 300));
  expect(screen.getByRole('button', { name: 'Undo' })).toBeVisible();
});

test('a second action restarts the undo timer', async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
    fakeDocumentsApi();
    renderRoute('/');
    await screen.findAllByRole('listitem');
    await user.click(within(row('Untitled')).getByRole('button', { name: 'Dismiss' }));
    await screen.findByText('Dismissed “Untitled”');
    await act(() => vi.advanceTimersByTimeAsync(7000));
    await user.click(within(row('Best of metadata in 2026')).getByRole('button', { name: 'Dismiss' }));
    await screen.findByText('Dismissed “Best of metadata in 2026”');
    await act(() => vi.advanceTimersByTimeAsync(7000));
    expect(screen.getByRole('button', { name: 'Undo' })).toBeVisible();
  } finally {
    vi.useRealTimers();
  }
});

test('acting on the only row of the last page moves back to the new last page', async () => {
  const many = Array.from({ length: 26 }, (_, i) => ({ ...summaries[0]!, id: 100 + i, title: `Post ${i}` }));
  const posted = fakeDocumentsApi(many);
  const { router } = renderRoute('/?page=2');
  await userEvent.click(await screen.findByRole('button', { name: 'Dismiss' }));
  await waitFor(() => expect(router.state.location.search).toEqual({}));
  expect(await screen.findAllByRole('listitem')).toHaveLength(25);
  expect(posted).toEqual(['125/dismiss']);
});

test('a suggestion from a feed I don’t follow says so and links to the feed', async () => {
  const [followed] = summaries;
  server.use(
    http.get('/api/documents', () =>
      page([
        { ...followed!, feed_status: 'active' },
        {
          ...followed!,
          id: 7,
          feed_id: 9,
          feed_title: 'Linked Blog',
          feed_status: 'candidate',
          title: 'Linked post',
        },
      ]),
    ),
  );
  renderRoute('/');
  const [plain, linked] = await screen.findAllByRole('listitem');
  expect(within(linked!).getByText(/^via/)).toHaveTextContent(/^via Linked Blog · not followed · /);
  expect(within(linked!).getByRole('link', { name: 'Linked Blog' })).toHaveAttribute('href', '/feeds/9');
  expect(within(plain!).getByText(/^Metadata · /)).toBeInTheDocument();
  expect(within(plain!).queryByText(/not followed/)).not.toBeInTheDocument();
  expect(within(plain!).queryByRole('link', { name: 'Metadata' })).not.toBeInTheDocument();
});
