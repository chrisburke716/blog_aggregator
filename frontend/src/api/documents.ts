import { keepPreviousData, useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { feedKeys } from './feeds';
import { client, ensureOk, type Schemas } from './client';
import type { paths } from './schema';

export type DocumentListParams = NonNullable<paths['/api/documents']['get']['parameters']['query']>;

// The Feeds toggle's one non-default sort; Newest is the bare URL. Library's sorts are fixed per tab.
export type ListSort = Extract<Schemas['DocumentSort'], 'priority'>;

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

export type DocumentAction = Schemas['DocumentAction'];
export type UndoableAction = 'save' | 'dismiss' | 'done' | 'unsave' | 'undone';

export const reverseAction: Record<UndoableAction, DocumentAction> = {
  save: 'unsave',
  dismiss: 'undismiss',
  done: 'undone',
  unsave: 'save',
  undone: 'done',
};

export function useDocumentAction() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ id, action }: { id: number; action: DocumentAction }) => {
      const result = await client.POST('/api/documents/{document_id}/{action}', {
        params: { path: { document_id: id, action } },
      });
      if (!result.data) {
        const detail = (result.error as { detail?: unknown } | undefined)?.detail;
        throw new Error(
          typeof detail === 'string' ? detail : `Couldn't ${action} (${result.response.status})`,
        );
      }
      return result.data;
    },
    // Invalidate rather than patch the cache: the response has no `top_topic`, so a patched row would lose its chip.
    // Candidates too: Suggested feeds counts and sorts by saved articles.
    onSuccess: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: documentKeys.all }),
        queryClient.invalidateQueries({ queryKey: feedKeys.candidates }),
      ]),
  });
}

/** Finds or creates the article's Obsidian note; resolves to the link that opens it. */
export function useOpenNote() {
  return useMutation({
    mutationFn: async (id: number) => {
      const result = await client.POST('/api/documents/{document_id}/note', {
        params: { path: { document_id: id } },
      });
      if (!result.data) {
        const detail = (result.error as { detail?: unknown } | undefined)?.detail;
        throw new Error(
          typeof detail === 'string' ? detail : `Couldn't open the note (${result.response.status})`,
        );
      }
      return result.data.obsidian_url;
    },
  });
}

/** Records that the article was opened. Nothing on screen shows `opened_at`, so nothing is invalidated. */
export function useMarkOpened() {
  return useMutation({
    mutationFn: async (id: number) =>
      ensureOk(
        await client.POST('/api/documents/{document_id}/{action}', {
          params: { path: { document_id: id, action: 'opened' } },
        }),
      ),
  });
}
