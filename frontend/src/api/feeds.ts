import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { client, ensureOk, type Schemas } from './client';
import { documentKeys } from './documents';

export const feedKeys = {
  all: ['feeds'] as const,
  followed: ['feeds', 'followed'] as const,
  candidates: ['feeds', 'candidates'] as const,
  graph: ['feeds', 'graph'] as const,
  detail: (id: number) => ['feeds', 'detail', id] as const,
};

/** The feeds I follow (not removed, not candidates). */
export function useFeeds() {
  return useQuery({
    queryKey: feedKeys.followed,
    queryFn: async () => ensureOk(await client.GET('/api/feeds')),
  });
}

/** Feeds of linked articles that I don't follow, already sorted by the API. */
export function useCandidateFeeds() {
  return useQuery({
    queryKey: feedKeys.candidates,
    queryFn: async () => ensureOk(await client.GET('/api/feeds/candidates')),
  });
}

/** Which feeds link to which, for the citation graph. */
export function useFeedGraph() {
  return useQuery({
    queryKey: feedKeys.graph,
    queryFn: async () => ensureOk(await client.GET('/api/feeds/graph')),
  });
}

/** Any feed by id, followed or not. `data` is null on 404. */
export function useFeed(id: number) {
  return useQuery({
    queryKey: feedKeys.detail(id),
    queryFn: async () => {
      const result = await client.GET('/api/feeds/{feed_id}', { params: { path: { feed_id: id } } });
      return result.response.status === 404 ? null : ensureOk(result);
    },
  });
}

export function useAddFeed() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (url: string) => {
      const result = await client.POST('/api/feeds', { body: { url } });
      if (!result.data) throw new Error(addFeedError(result.error, result.response.status));
      // 200 also covers re-adding a removed feed, so "already following" is judged by the list from before the
      // add (not yet invalidated here); without that list, trust the status.
      const followed = queryClient.getQueryData<Schemas['FeedResponse'][]>(feedKeys.followed);
      const id = result.data.id;
      const created =
        result.response.status === 201 || (followed ? !followed.some((f) => f.id === id) : false);
      return { feed: result.data, created };
    },
    // Awaited: the caller opens the feed's page, which must not flash its old state.
    onSuccess: () => invalidateFeedsAndDocuments(queryClient),
  });
}

export function useImportOpml() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) => {
      const result = await client.POST('/api/feeds/import', { body: { opml: await file.text() } });
      if (!result.data) throw new Error(importError(result.error, result.response.status));
      return result.data;
    },
    // Settled, not success: feeds commit one by one, so a failed import may still have added some.
    onSettled: () => invalidateFeedsAndDocuments(queryClient),
  });
}

export function useRemoveFeed() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (feedId: number) =>
      ensureOk(await client.DELETE('/api/feeds/{feed_id}', { params: { path: { feed_id: feedId } } })),
    // Not awaited: the caller leaves the removed feed's page, which would show "not followed" once it refetches.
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
    // 'all': a cached, inactive feed page (a removed feed just re-added) must be fresh before it is opened.
    queryClient.invalidateQueries({ queryKey: feedKeys.all, refetchType: 'all' }),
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

function importError(error: unknown, status: number): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  if (typeof detail === 'string') return detail;
  // The only request validation on this body is the size cap.
  if (Array.isArray(detail)) return 'The file is over 1 MB';
  return `Couldn't import the file (${status})`;
}
