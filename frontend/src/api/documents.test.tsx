import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { renderHook, waitFor } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import type { ReactNode } from 'react';
import { summaries } from '../test/handlers';
import { server } from '../test/server';
import { reverseAction, useDocumentAction, useDocuments } from './documents';

function renderWithClient<T>(hook: () => T) {
  const queryClient = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const wrapper = ({ children }: { children: ReactNode }) => (
    <QueryClientProvider client={queryClient}>{children}</QueryClientProvider>
  );
  return renderHook(hook, { wrapper }).result;
}

test('an action posts to the article and refetches the lists', async () => {
  const posted: string[] = [];
  let listCalls = 0;
  server.use(
    http.get('/api/documents', () => {
      listCalls += 1;
      return HttpResponse.json({ items: summaries, total: summaries.length });
    }),
    http.post('/api/documents/:id/:action', ({ params }) => {
      posted.push(`${String(params.id)}/${String(params.action)}`);
      return HttpResponse.json({ ...summaries[0], triage: 'saved' });
    }),
  );
  const result = renderWithClient(() => ({ list: useDocuments({}), act: useDocumentAction() }));
  await waitFor(() => expect(result.current.list.isSuccess).toBe(true));

  result.current.act.mutate({ id: 1, action: 'save' });

  await waitFor(() => expect(result.current.act.isSuccess).toBe(true));
  expect(posted).toEqual(['1/save']);
  await waitFor(() => expect(listCalls).toBe(2));
});

test('a refused move shows the server message', async () => {
  server.use(
    http.post('/api/documents/:id/:action', () =>
      HttpResponse.json({ detail: "Can't save a dismissed article" }, { status: 409 }),
    ),
  );
  const result = renderWithClient(() => useDocumentAction());
  result.current.mutate({ id: 1, action: 'save' });
  await waitFor(() => expect(result.current.isError).toBe(true));
  expect(result.current.error?.message).toBe("Can't save a dismissed article");
});

test('each undoable action has the reverse move that brings the row back', () => {
  expect(reverseAction).toEqual({
    save: 'unsave',
    dismiss: 'undismiss',
    done: 'undone',
    unsave: 'save',
    undone: 'done',
  });
});
