---
id: T-006
title: Frontend scaffold
milestone: M1
status: todo
blocked_by: [T-002, T-007]
---

## Scope
- Vite + React + TypeScript in `frontend/`
- MUI with a custom theme (not the default look — pick a placeholder style deliberately)
- TanStack Query (+ Router per D-04), typed API client (consider generating from FastAPI's OpenAPI schema)
- ESLint + Prettier, Vitest
- Dev proxy to backend

## Carried over from T-007
The frontend skill assumes these exist; build them in the scaffold:
- `npm run gen:api` (openapi-typescript → `src/api/schema.d.ts`), `npm run typecheck`, `npm run lint`, `npm test`
- `src/api/client.ts` (openapi-fetch, no baseUrl) and a Vite dev proxy for `/api`
- `src/test/`: setup, MSW server + handlers, a render helper with a fresh `QueryClient` (`retry: false`)
- DOMPurify installed (used by `ArticleContent` later)
- ESLint: `react-hooks`, `jsx-a11y`, `react/no-danger`; `--max-warnings 0`

## Notes
I have less FE experience → T-007's frontend skills should land first so the scaffold follows them.

## Acceptance
- [ ] App shell with nav placeholder renders and calls backend health endpoint
- [ ] lint + test pass
