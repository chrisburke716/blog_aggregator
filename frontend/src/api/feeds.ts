import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { client, ensureOk } from './client';
import { documentKeys } from './documents';

export const feedKeys = {
  all: ['feeds'] as const,
};

/** The feeds I follow (not removed, not candidates). */
export function useFeeds() {
  return useQuery({
    queryKey: feedKeys.all,
    queryFn: async () => ensureOk(await client.GET('/api/feeds')),
  });
}

export function useAddFeed() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (url: string) => {
      const result = await client.POST('/api/feeds', { body: { url } });
      if (!result.data) throw new Error(addFeedError(result.error, result.response.status));
      // 200 means the URL was already a feed (now followed again if it was removed).
      return { feed: result.data, created: result.response.status === 201 };
    },
    // Awaited: the caller opens the new feed's page, which looks the feed up in this list.
    onSuccess: () => invalidateFeedsAndDocuments(queryClient),
  });
}

export function useRemoveFeed() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (feedId: number) =>
      ensureOk(await client.DELETE('/api/feeds/{feed_id}', { params: { path: { feed_id: feedId } } })),
    // Not awaited: the caller leaves the removed feed's page, which would show "not followed" once the list is fresh.
    onSuccess: () => void invalidateFeedsAndDocuments(queryClient),
  });
}

export function useRefreshFeeds() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => ensureOk(await client.POST('/api/feeds/refresh')),
    // Refresh changes each feed's fetch status and title too. Not awaited: the caller may move to another page,
    // so waiting for this one's refetch would only delay it.
    onSuccess: () => void invalidateFeedsAndDocuments(queryClient),
  });
}

function invalidateFeedsAndDocuments(queryClient: ReturnType<typeof useQueryClient>) {
  return Promise.all([
    queryClient.invalidateQueries({ queryKey: feedKeys.all }),
    queryClient.invalidateQueries({ queryKey: documentKeys.all }),
  ]);
}

// 422/502 carry a string from the API; FastAPI's own URL validation sends a list of field errors instead.
function addFeedError(error: unknown, status: number): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return 'Enter an http(s) URL';
  return `Couldn't add the feed (${status})`;
}
