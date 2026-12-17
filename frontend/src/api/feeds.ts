import { useMutation, useQueryClient } from '@tanstack/react-query';
import { client, ensureOk } from './client';
import { documentKeys } from './documents';

export function useRefreshFeeds() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async () => ensureOk(await client.POST('/api/feeds/refresh')),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: documentKeys.all }),
  });
}
