import createClient from 'openapi-fetch';
import type { components, paths } from './schema';

export const client = createClient<paths>({
  // Schema paths already start with /api. The origin is explicit because Node's fetch (tests) needs absolute URLs.
  baseUrl: window.location.origin,
  // Look fetch up per call: openapi-fetch otherwise keeps the one from import time, before MSW patches it in tests.
  fetch: (request) => globalThis.fetch(request),
});

export type Schemas = components['schemas'];

/** Throws a real Error for any non-2xx response, so TanStack Query's error state has a message. */
export function ensureOk<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (!result.response.ok) {
    const detail = (result.error as { detail?: unknown } | undefined)?.detail;
    throw new Error(`${result.response.status}${detail ? `: ${JSON.stringify(detail)}` : ''}`);
  }
  return result.data as T;
}
