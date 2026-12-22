import { http, HttpResponse } from 'msw';
import type { Schemas } from '../api/client';
import { summaries } from './handlers';
import { server } from './server';

const moves: Partial<Record<Schemas['DocumentAction'], Partial<Schemas['DocumentListItem']>>> = {
  save: { triage: 'saved' },
  unsave: { triage: 'new' },
  dismiss: { triage: 'dismissed' },
  undismiss: { triage: 'new' },
  done: { done_at: '2026-12-22T10:00:00Z' },
  undone: { done_at: null },
};

/** A documents API that applies actions and honours the `triage`/`done` filters and paging. Returns the posted actions. */
export function fakeDocumentsApi(initial = summaries) {
  const docs = initial.map((d) => ({ ...d }));
  const posted: string[] = [];
  server.use(
    http.get('/api/documents', ({ request }) => {
      const q = new URL(request.url).searchParams;
      const items = docs.filter(
        (d) =>
          (!q.get('triage') || d.triage === q.get('triage')) &&
          (!q.get('done') || (d.done_at !== null) === (q.get('done') === 'true')),
      );
      const offset = Number(q.get('offset') ?? 0);
      const limit = Number(q.get('limit') ?? 25);
      return HttpResponse.json({
        items: items.slice(offset, offset + limit),
        total: items.length,
      } satisfies Schemas['DocumentPage']);
    }),
    http.post('/api/documents/:id/:action', ({ params }) => {
      const action = String(params.action) as Schemas['DocumentAction'];
      const doc = docs.find((d) => d.id === Number(params.id))!;
      posted.push(`${doc.id}/${action}`);
      Object.assign(doc, moves[action]);
      return HttpResponse.json(doc satisfies Schemas['DocumentSummary']);
    }),
  );
  return posted;
}
