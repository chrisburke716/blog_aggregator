import { useQuery } from '@tanstack/react-query';
import { client, ensureOk } from './client';

export const healthKeys = {
  all: ['health'] as const,
};

export function useHealth() {
  return useQuery({
    queryKey: healthKeys.all,
    queryFn: async () => ensureOk(await client.GET('/api/health')),
  });
}
