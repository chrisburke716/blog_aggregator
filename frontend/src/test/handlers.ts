import { http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';

// Default happy-path handlers. Tests override with server.use(...) for error and empty cases.
export const handlers = [
  http.get('/api/health', () =>
    HttpResponse.json({ ok: true, database: true } satisfies Schemas['HealthResponse']),
  ),
];
