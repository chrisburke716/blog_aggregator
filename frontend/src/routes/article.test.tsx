import { focusManager } from '@tanstack/react-query';
import { act, screen, waitFor, within } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { openExternalApp } from '../openExternalApp';
import { detail } from '../test/handlers';
import { hold } from '../test/hold';
import { renderRoute } from '../test/render';
import { server } from '../test/server';

vi.mock('../openExternalApp');
beforeEach(() => vi.mocked(openExternalApp).mockClear());

const serve = (doc: Partial<Schemas['DocumentDetail']>) =>
  server.use(http.get('/api/documents/:id', () => HttpResponse.json({ ...detail, ...doc })));

test('shows a skeleton while loading', async () => {
  server.use(http.get('/api/documents/:id', () => new Promise(() => {})));
  renderRoute('/articles/1');
  expect(await screen.findByRole('status', { name: 'Loading article' })).toBeInTheDocument();
});

test('shows the title, feed, author, date, a link to the original and the content', async () => {
  renderRoute('/articles/1');
  expect(
    await screen.findByRole('heading', { level: 1, name: 'Best of metadata in 2026' }),
  ).toBeInTheDocument();
  expect(screen.getByText(/Metadata · Murat · .*2026/)).toBeInTheDocument();
  const original = screen.getByRole('link', { name: 'Open original' });
  expect(original).toHaveAttribute('href', 'https://example.com/best-of-2026');
  expect(original).toHaveAttribute('target', '_blank');
  expect(original).toHaveAttribute('rel', 'noopener noreferrer');
  expect(screen.getByRole('article')).toHaveTextContent('Hello there.');
});

test('asks the API for the article in the URL', async () => {
  const ids: string[] = [];
  server.use(
    http.get('/api/documents/:id', ({ params }) => {
      ids.push(String(params.id));
      return HttpResponse.json(detail);
    }),
  );
  renderRoute('/articles/42');
  await screen.findByRole('article');
  expect(ids).toEqual(['42']);
});

test('renders math and drops spacer paragraphs in the content', async () => {
  serve({ content_html: '<p>a</p><p><br></p><p>so $x^2$ holds</p>' });
  renderRoute('/articles/1');
  const article = await screen.findByRole('article');
  expect(article.querySelector('math annotation')).toHaveTextContent('x^2');
  expect(article.querySelector('p > br')).toBeNull();
});

test('strips scripts and event handlers from the content', async () => {
  serve({
    content_html: '<p>ok</p><script>window.x=1</script><img src="a.png" onerror="alert(1)" alt="pic">',
  });
  renderRoute('/articles/1');
  const article = await screen.findByRole('article');
  expect(article.querySelector('script')).toBeNull();
  expect(within(article).getByRole('img', { name: 'pic' })).not.toHaveAttribute('onerror');
});

test('content links open in a new tab and images load lazily', async () => {
  serve({
    content_html: '<a href="https://x.example" target="_self" rel="opener">x</a><img src="a.png" alt="pic">',
  });
  renderRoute('/articles/1');
  const article = await screen.findByRole('article');
  const link = within(article).getByRole('link', { name: 'x' });
  expect(link).toHaveAttribute('target', '_blank');
  expect(link).toHaveAttribute('rel', 'noopener noreferrer');
  expect(within(article).getByRole('img', { name: 'pic' })).toHaveAttribute('loading', 'lazy');
});

test('an article without stored content shows its excerpt and a link to read it on the site', async () => {
  serve({ content_html: null, excerpt: 'Just the summary.', content_status: 'stub' });
  renderRoute('/articles/1');
  expect(await screen.findByText('Just the summary.')).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Read the full article on the site' })).toHaveAttribute(
    'href',
    'https://example.com/best-of-2026',
  );
});

test('an untitled article is headed Untitled', async () => {
  serve({ title: null });
  renderRoute('/articles/1');
  expect(await screen.findByRole('heading', { level: 1, name: 'Untitled' })).toBeInTheDocument();
});

test('a missing article says so and links back', async () => {
  server.use(
    http.get('/api/documents/:id', () =>
      HttpResponse.json({ detail: 'Document not found' }, { status: 404 }),
    ),
  );
  renderRoute('/articles/999');
  expect(await screen.findByRole('heading', { level: 1, name: 'Article not found' })).toBeInTheDocument();
  expect(screen.getByRole('link', { name: 'Back' })).toHaveAttribute('href', '/');
});

test('a non-number id is not found without asking the API', async () => {
  // The default handler would answer; the test fails on any request it doesn't expect.
  server.use(http.get('/api/documents/:id', () => HttpResponse.error()));
  renderRoute('/articles/abc');
  expect(await screen.findByRole('heading', { level: 1, name: 'Article not found' })).toBeInTheDocument();
});

test('a load error shows an alert, and Retry loads it again', async () => {
  server.use(http.get('/api/documents/:id', () => new HttpResponse(null, { status: 500 })));
  renderRoute('/articles/1');
  expect(await screen.findByText(/Couldn't load the article \(500\)/)).toBeInTheDocument();

  const response = hold();
  server.use(
    http.get('/api/documents/:id', async () => {
      await response.wait;
      return HttpResponse.json(detail);
    }),
  );
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('status', { name: 'Loading article' })).toBeInTheDocument();
  response.release();
  expect(await screen.findByRole('article')).toBeInTheDocument();
});

test('a refetch failing after a success keeps the error and shows Retrying… while it retries', async () => {
  renderRoute('/articles/1');
  await screen.findByRole('article');

  server.use(http.get('/api/documents/:id', () => new HttpResponse(null, { status: 503 })));
  // Switching back to the tab refetches a stale query.
  act(() => {
    focusManager.setFocused(false);
    focusManager.setFocused(true);
  });
  expect(await screen.findByText(/Couldn't load the article \(503\)/)).toBeInTheDocument();

  const response = hold();
  server.use(
    http.get('/api/documents/:id', async () => {
      await response.wait;
      return HttpResponse.json(detail);
    }),
  );
  await userEvent.click(screen.getByRole('button', { name: 'Retry' }));
  expect(await screen.findByRole('button', { name: 'Retrying…' })).toBeDisabled();
  response.release();
  expect(await screen.findByRole('article')).toBeInTheDocument();
  focusManager.setFocused(undefined);
});

test('in-page links stay in the tab', async () => {
  serve({ content_html: '<a href="#fn1">1</a>' });
  renderRoute('/articles/1');
  const link = within(await screen.findByRole('article')).getByRole('link', { name: '1' });
  expect(link).not.toHaveAttribute('target');
});

test('an id that only looks like a number (1e2) is not found', async () => {
  server.use(http.get('/api/documents/:id', () => HttpResponse.error()));
  renderRoute('/articles/1e2');
  expect(await screen.findByRole('heading', { level: 1, name: 'Article not found' })).toBeInTheDocument();
});

test('shows each topic’s score in the order the API gives, and none when unscored', async () => {
  const score = (topic: string, name: string, value: number) => ({
    topic,
    name,
    score: value,
    model: 'gpt-6-luna',
    scored_at: '2026-12-02T10:00:00Z',
  });
  serve({ scores: [score('evals', 'LLM evals', 0.855), score('db', 'Databases', 0.1)] });
  const { unmount } = renderRoute('/articles/1');
  const labels = await screen.findAllByText(/^(LLM evals|Databases) \d\.\d\d$/);
  expect(labels.map((l) => l.textContent)).toEqual(['LLM evals 0.86', 'Databases 0.10']);
  unmount();

  serve({ scores: [] });
  renderRoute('/articles/1');
  await screen.findByRole('heading', { level: 1 });
  expect(screen.queryByText(/\d\.\d\d$/)).not.toBeInTheDocument();
});

const recordPosts = (respond: (action: string) => Partial<Schemas['DocumentDetail']> = () => ({})) => {
  const posted: string[] = [];
  let state: Partial<Schemas['DocumentDetail']> = {};
  server.use(
    http.get('/api/documents/:id', () => HttpResponse.json({ ...detail, ...state })),
    http.post('/api/documents/:id/:action', ({ params }) => {
      posted.push(`${String(params.id)}/${String(params.action)}`);
      state = { ...state, ...respond(String(params.action)) };
      return HttpResponse.json({ ...detail, ...state });
    }),
  );
  return posted;
};

test('opening an article marks it opened, once', async () => {
  const posted = recordPosts();
  renderRoute('/articles/1');
  await screen.findByRole('article');
  await waitFor(() => expect(posted).toEqual(['1/opened']));
});

test('a missing article is not marked opened', async () => {
  const posted: string[] = [];
  server.use(
    http.get('/api/documents/:id', () =>
      HttpResponse.json({ detail: 'Document not found' }, { status: 404 }),
    ),
    http.post('/api/documents/:id/:action', ({ params }) => {
      posted.push(String(params.action));
      return HttpResponse.json(detail);
    }),
  );
  renderRoute('/articles/999');
  await screen.findByRole('heading', { level: 1, name: 'Article not found' });
  expect(posted).toEqual([]);
});

test('the article page offers Save and Done but not Dismiss, and they flip after the action', async () => {
  const posted = recordPosts((action) =>
    action === 'save' ? { triage: 'saved' } : action === 'done' ? { done_at: '2026-12-22T10:00:00Z' } : {},
  );
  renderRoute('/articles/1');
  const actions = await screen.findByRole('group', { name: 'Actions for Best of metadata in 2026' });
  expect(within(actions).queryByRole('button', { name: 'Dismiss' })).not.toBeInTheDocument();

  await userEvent.click(within(actions).getByRole('button', { name: 'Save' }));
  await waitFor(() =>
    expect(within(actions).getByRole('button', { name: 'Save' })).toHaveAttribute('aria-pressed', 'true'),
  );
  await userEvent.click(within(actions).getByRole('button', { name: 'Done' }));
  await waitFor(() =>
    expect(within(actions).getByRole('button', { name: 'Done' })).toHaveAttribute('aria-pressed', 'true'),
  );
  expect(posted).toEqual(['1/opened', '1/save', '1/done']);
});

test('a failed action on the article page says so', async () => {
  server.use(
    http.post('/api/documents/:id/:action', ({ params }) =>
      params.action === 'opened'
        ? HttpResponse.json(detail)
        : HttpResponse.json({ detail: "Can't save a dismissed article" }, { status: 409 }),
    ),
  );
  renderRoute('/articles/1');
  await userEvent.click(await screen.findByRole('button', { name: 'Save' }));
  expect(await screen.findByRole('alert')).toHaveTextContent("Can't save a dismissed article");
});

test('Back returns to the page the article was opened from', async () => {
  const { router } = renderRoute('/feeds');
  await userEvent.click(await screen.findByRole('link', { name: 'Best of metadata in 2026' }));
  await screen.findByRole('article');
  await userEvent.click(screen.getByRole('link', { name: 'Back' }));
  await waitFor(() => expect(router.state.location.pathname).toBe('/feeds'));
});

test('Back on a direct visit goes to Suggestions', async () => {
  const { router } = renderRoute('/articles/1');
  await screen.findByRole('article');
  const back = screen.getByRole('link', { name: 'Back' });
  expect(back).toHaveAttribute('href', '/');
  await userEvent.click(back);
  await waitFor(() => expect(router.state.location.pathname).toBe('/'));
});

test('Ctrl-click on Back leaves the page to the browser (new tab), not history back', async () => {
  const user = userEvent.setup();
  const { router } = renderRoute('/feeds');
  await user.click(await screen.findByRole('link', { name: 'Best of metadata in 2026' }));
  await screen.findByRole('article');
  await user.keyboard('{Control>}');
  await user.click(screen.getByRole('link', { name: 'Back' }));
  await user.keyboard('{/Control}');
  expect(router.state.location.pathname).toBe('/articles/1');
});

test('a dismissed article shows Dismiss pressed so it can be undismissed', async () => {
  const posted = recordPosts((action) => (action === 'undismiss' ? { triage: 'new' } : {}));
  server.use(http.get('/api/documents/:id', () => HttpResponse.json({ ...detail, triage: 'dismissed' })));
  renderRoute('/articles/1');
  const dismiss = await screen.findByRole('button', { name: 'Dismiss' });
  expect(dismiss).toHaveAttribute('aria-pressed', 'true');
  await userEvent.click(dismiss);
  await waitFor(() => expect(posted).toContain('1/undismiss'));
});

const summary = (id: number, title: string, feed: Partial<Schemas['DocumentSummary']> = {}) =>
  ({ ...detail, id, title, ...feed }) satisfies Schemas['DocumentSummary'];

test('lists linked articles in order, each opening its article page', async () => {
  serve({
    links: [
      summary(11, 'Linked post', { feed_id: 9, feed_title: 'Linked Blog', feed_status: 'candidate' }),
      summary(12, 'Followed post', { feed_status: 'active' }),
    ],
  });
  renderRoute('/articles/1');
  const section = await screen.findByRole('region', { name: 'Linked articles' });
  const items = within(section).getAllByRole('listitem');
  expect(items.map((li) => within(li).getAllByRole('link')[0]!.textContent)).toEqual([
    'Linked post',
    'Followed post',
  ]);
  expect(within(items[0]!).getByRole('link', { name: 'Linked post' })).toHaveAttribute(
    'href',
    '/articles/11',
  );
  expect(items[0]).toHaveTextContent(/via Linked Blog · not followed/);
  expect(items[1]).not.toHaveTextContent(/not followed/);
});

test('an article with no links has no linked sections', async () => {
  renderRoute('/articles/1');
  await screen.findByRole('heading', { level: 1, name: 'Best of metadata in 2026' });
  expect(screen.queryByRole('region', { name: 'Linked articles' })).not.toBeInTheDocument();
  expect(screen.queryByText(/Linked from/)).not.toBeInTheDocument();
});

test('a linked article says which articles link to it', async () => {
  serve({
    feed_id: 9,
    feed_title: 'Linked Blog',
    feed_status: 'candidate',
    linked_from: [summary(21, 'Newer citing post'), summary(22, 'Older citing post')],
  });
  renderRoute('/articles/1');
  const line = await screen.findByText(/Linked from/);
  expect(within(line).getByRole('link', { name: 'Newer citing post' })).toHaveAttribute(
    'href',
    '/articles/21',
  );
  expect(within(line).getByRole('link', { name: 'Older citing post' })).toHaveAttribute(
    'href',
    '/articles/22',
  );
  expect(screen.getByText(/^via/)).toHaveTextContent(/^via Linked Blog · not followed · Murat · /);
});

test('Notes opens the link the API returns, and is disabled until it does', async () => {
  const response = hold();
  server.use(
    http.post('/api/documents/:id/note', async ({ params }) => {
      await response.wait;
      return HttpResponse.json({ obsidian_url: `obsidian://open?path=${String(params.id)}` });
    }),
  );
  renderRoute('/articles/1');
  const button = await screen.findByRole('button', { name: 'Notes' });
  await userEvent.click(button);
  expect(button).toBeDisabled();
  expect(openExternalApp).not.toHaveBeenCalled();
  response.release();
  await waitFor(() => expect(openExternalApp).toHaveBeenCalledExactlyOnceWith('obsidian://open?path=1'));
  expect(button).toBeEnabled();
});

test('a failed Notes click shows the API’s message and opens nothing; the next click works', async () => {
  server.use(
    http.post(
      '/api/documents/:id/note',
      () => HttpResponse.json({ detail: "The notes folder isn't set" }, { status: 503 }),
      { once: true },
    ),
  );
  renderRoute('/articles/1');
  const button = await screen.findByRole('button', { name: 'Notes' });
  await userEvent.click(button);
  expect(await screen.findByText("The notes folder isn't set")).toBeInTheDocument();
  expect(openExternalApp).not.toHaveBeenCalled();
  await userEvent.click(button);
  await waitFor(() => expect(openExternalApp).toHaveBeenCalledOnce());
  expect(screen.queryByText("The notes folder isn't set")).not.toBeInTheDocument();
});

test('a Notes error doesn’t follow to the next article', async () => {
  server.use(
    http.post('/api/documents/:id/note', () => HttpResponse.json({ detail: 'No folder' }, { status: 503 })),
  );
  const { router } = renderRoute('/articles/1');
  await userEvent.click(await screen.findByRole('button', { name: 'Notes' }));
  await screen.findByText('No folder');
  await act(() => router.navigate({ to: '/articles/$documentId', params: { documentId: '2' } }));
  await screen.findByRole('button', { name: 'Notes' });
  expect(screen.queryByText('No folder')).not.toBeInTheDocument();
});
