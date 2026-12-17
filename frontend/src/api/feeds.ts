import { useMutation, useQueryClient } from '@tanstack/react-query';
import { client, ensureOk } from './client';
import { documentKeys } from './documents';

export function useRefreshFeeds() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => ensureOk(await client.POST('/api/feeds/refresh')),
    // Not awaited: the caller may move to another page, so waiting for this one's refetch would only delay it.
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: documentKeys.all }),
  });
}
