import { http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';

const first: Schemas['DocumentListItem'] = {
  id: 1,
  feed_id: 1,
  feed_title: 'Metadata',
  title: 'Best of metadata in 2026',
  url: 'https://example.com/best-of-2026',
  author: 'Murat',
  published_at: '2026-12-01T10:00:00Z',
  excerpt: 'A look back at the year.',
  word_count: 1200,
  content_status: 'full',
  priority: 0.855,
  triage: 'new',
  triaged_at: null,
  done_at: null,
  top_topic: {
    topic: 'evals',
    name: 'LLM evals',
    score: 0.855,
    model: 'gpt-6-luna',
    scored_at: '2026-12-02T10:00:00Z',
  },
};

export const summaries: Schemas['DocumentListItem'][] = [
  first,
  {
    id: 2,
    feed_id: 2,
    feed_title: 'Hamel',
    title: null,
    url: 'https://example.com/untitled',
    author: null,
    published_at: null,
    excerpt: null,
    word_count: null,
    content_status: 'stub',
    priority: null,
    triage: 'new',
    triaged_at: null,
    done_at: null,
  },
];

export const detail: Schemas['DocumentDetail'] = {
  ...first,
  content_html: '<p>Hello <a href="https://example.com/x">there</a>.</p>',
  scores: [],
  links: [],
  linked_from: [],
  labels: [],
};

export const metadataFeed: Schemas['FeedResponse'] = {
  id: 1,
  feed_url: 'https://example.com/feed.xml',
  site_url: 'https://example.com',
  title: 'Metadata',
  status: 'active',
  last_fetched_at: '2026-12-17T10:00:00Z',
  last_fetch_status: 'ok',
  last_fetch_error: null,
};

export const untitledFeed: Schemas['FeedResponse'] = {
  id: 2,
  feed_url: 'https://hamel.example/index.xml',
  site_url: null,
  title: null,
  status: 'paused',
  last_fetched_at: null,
  last_fetch_status: null,
  last_fetch_error: null,
};

export const feeds = [metadataFeed, untitledFeed];

export const candidateFeed: Schemas['CandidateFeedResponse'] = {
  id: 9,
  feed_url: 'https://linked.example/feed.xml',
  site_url: 'https://linked.example',
  title: 'Linked Blog',
  status: 'candidate',
  last_fetched_at: null,
  last_fetch_status: null,
  last_fetch_error: null,
  articles: 5,
  saved: 2,
  cited_by: 3,
};

export const candidates = [candidateFeed];

export const feedGraph: Schemas['FeedGraphResponse'] = {
  nodes: [
    { id: 1, title: 'Metadata', site_url: 'https://example.com', status: 'active', cited: 0 },
    { id: 9, title: 'Linked Blog', site_url: 'https://linked.example', status: 'candidate', cited: 4 },
  ],
  edges: [{ source: 1, target: 9, articles: 4 }],
};

// Default happy-path handlers. Tests override with server.use(...) for error and empty cases.
export const handlers = [
  http.get('/api/documents', () =>
    HttpResponse.json({ items: summaries, total: summaries.length } satisfies Schemas['DocumentPage']),
  ),
  http.get('/api/documents/:id', () => HttpResponse.json(detail satisfies Schemas['DocumentDetail'])),
  // Before /:action, which would match "note" too.
  http.post('/api/documents/:id/note', () =>
    HttpResponse.json({ obsidian_url: 'obsidian://open?path=note' } satisfies Schemas['NoteLink']),
  ),
  http.post('/api/documents/:id/:action', () =>
    HttpResponse.json(first satisfies Schemas['DocumentSummary']),
  ),
  http.post('/api/feeds/refresh', () => HttpResponse.json([] satisfies Schemas['RefreshResponse'][])),
  http.get('/api/feeds', () => HttpResponse.json(feeds satisfies Schemas['FeedResponse'][])),
  // Before /api/feeds/:id, which would match "candidates" and "graph" too.
  http.get('/api/feeds/graph', () => HttpResponse.json(feedGraph)),
  http.get('/api/feeds/candidates', () =>
    HttpResponse.json(candidates satisfies Schemas['CandidateFeedResponse'][]),
  ),
  http.get('/api/feeds/:id', ({ params }) => {
    const feed = [...feeds, ...candidates].find((f) => String(f.id) === params.id);
    return feed
      ? HttpResponse.json(feed satisfies Schemas['FeedResponse'])
      : HttpResponse.json({ detail: 'Feed not found' }, { status: 404 });
  }),
  http.post('/api/feeds', () => HttpResponse.json(metadataFeed, { status: 201 })),
  http.post('/api/feeds/import', () =>
    HttpResponse.json([
      { url: metadataFeed.feed_url, status: 'already_following', feed: metadataFeed, error: null },
    ] satisfies Schemas['ImportResult'][]),
  ),
  http.delete('/api/feeds/:id', () => new HttpResponse(null, { status: 204 })),
];
