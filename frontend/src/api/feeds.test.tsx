import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import type { ReactNode } from 'react';
import { metadataFeed } from '../test/handlers';
import { server } from '../test/server';
import { useAddFeed } from './feeds';

function addFeedHook() {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  return renderHook(() => useAddFeed(), { wrapper }).result;
}

test('adding a new feed reports it as created', async () => {
  const result = addFeedHook();
  result.current.mutate('https://example.com');
  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  expect(result.current.data).toEqual({ feed: metadataFeed, created: true });
});

test('adding a feed already followed reports it as not created', async () => {
  server.use(http.post('/api/feeds', () => HttpResponse.json(metadataFeed, { status: 200 })));
  const result = addFeedHook();
  result.current.mutate('https://example.com');
  await waitFor(() => expect(result.current.isSuccess).toBe(true));
  expect(result.current.data?.created).toBe(false);
});

test.each([
  [
    'a 422 string detail',
    422,
    { detail: 'No feed found at https://example.com' },
    'No feed found at https://example.com',
  ],
  [
    'a 422 validation list',
    422,
    { detail: [{ loc: ['body', 'url'], msg: 'bad', type: 'url_scheme' }] },
    'Enter an http(s) URL',
  ],
  [
    'a 502 string detail',
    502,
    { detail: 'Could not fetch https://example.com' },
    'Could not fetch https://example.com',
  ],
  ['a response without a detail', 500, null, "Couldn't add the feed (500)"],
])('%s becomes a readable error', async (_, status, body, message) => {
  server.use(http.post('/api/feeds', () => HttpResponse.json(body, { status })));
  const result = addFeedHook();
  result.current.mutate('https://example.com');
  await waitFor(() => expect(result.current.isError).toBe(true));
  expect(result.current.error?.message).toBe(message);
});
