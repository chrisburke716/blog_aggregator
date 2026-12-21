import { keepPreviousData, useQuery } from '@tanstack/react-query';
import { client, ensureOk, type Schemas } from './client';
import type { paths } from './schema';

export type DocumentListParams = NonNullable<paths['/api/documents']['get']['parameters']['query']>;

// Newest is the URL's default, so only the non-default sort is ever stored.
export type ListSort = Exclude<Schemas['DocumentSort'], 'newest'>;

export const documentKeys = {
  all: ['documents'] as const,
  list: (params: DocumentListParams) => [...documentKeys.all, 'list', params] as const,
  detail: (id: number) => [...documentKeys.all, 'detail', id] as const,
};

export function useDocuments(params: DocumentListParams) {
  return useQuery({
    queryKey: documentKeys.list(params),
    queryFn: async () => ensureOk(await client.GET('/api/documents', { params: { query: params } })),
    // Keeps the current page on screen while the next one loads, instead of flashing the skeleton.
    placeholderData: keepPreviousData,
  });
}

/** `data` is null when the article doesn't exist (404), so the page can tell "not found" from a failure. */
export function useDocument(id: number) {
  return useQuery({
    queryKey: documentKeys.detail(id),
    queryFn: async () => {
      const result = await client.GET('/api/documents/{document_id}', {
        params: { path: { document_id: id } },
      });
      return result.response.status === 404 ? null : ensureOk(result);
    },
  });
}
