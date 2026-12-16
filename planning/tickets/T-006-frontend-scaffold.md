---
id: T-006
title: Frontend scaffold
milestone: M1
status: done
blocked_by: []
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
- [x] App shell with nav placeholder renders and calls backend health endpoint
- [x] lint + test pass

## Implementation notes (2026-12-15)
- `frontend/`: Vite 8, React 19, MUI 9, TanStack Query 5 + Router 1 (code-based routes, registered in
  `src/router.ts`), openapi-fetch + openapi-typescript, DOMPurify installed. Vitest 4 + RTL + MSW 2.
- App shell (`routes/__root.tsx`): app bar with nav, `main` container. Home page shows backend health with
  loading / error-with-retry / data states and three tests. Health has no empty state.
- Placeholder theme: muted teal primary, serif headings, warm off-white background. Light mode only.
- `make install|lint|typecheck|test|check|format` now cover the frontend; new `make dev-fe` and `make gen-api`.
- Deviations from the skill (skill updated):
  - TypeScript 5.9, not 6/7: openapi-typescript and typescript-eslint don't support them yet. ESLint 9, not 10:
    jsx-a11y doesn't support 10.
  - Client `baseUrl` is `window.location.origin`, not empty: Node's fetch in tests needs absolute URLs. Paths
    still carry `/api`.
  - Client passes `fetch: (r) => globalThis.fetch(r)`: openapi-fetch otherwise keeps the import-time fetch,
    which MSW hasn't patched yet, so tests hit the network.
  - The error check from the skill's example moved into one helper, `ensureOk` in `api/client.ts`.
- Verified: `make check` passes (8 backend + 4 frontend tests); `make dev` + `make dev-fe` serve the app and
  `/api/health` through the Vite proxy. `react/no-danger` confirmed to fire.

## Manual QA
All passed (user, 2026-12-15). Corrected by T-015's `/qa` run: the "Retrying…" check could never pass as written
(with the backend down from the start, TanStack Query shows the loading state during a retry; "Retrying…" only
appears when a refetch fails after a success), and `/nope` logged a router warning (now a real not-found page).

Run `make migrate`, then `make dev` and `make dev-fe` in two terminals, and open http://localhost:5173.
- [x] The page shows a teal app bar with "Blog Aggregator" and a visible white "Home" link, the "Articles"
      heading, and a green "Backend OK, database connected" alert.
- [x] Tab from the address bar: focus lands on "Home" with a visible focus outline; Enter keeps you on `/`.
- [x] Stop `make dev` and reload: a grey skeleton briefly, then (about a second later) a red "Backend
      unavailable" alert with a Retry button.
- [x] Start `make dev` again and click Retry: the button reads "Retrying…" while disabled, then the green alert.
- [x] `curl -i localhost:5173/api/health` returns `200` with `{"ok":true,"database":true}` (proxy works).
- [x] Open http://localhost:5173/nope: the app bar still renders (TanStack's default not-found text below it).
- [x] Browser console has no errors or warnings, apart from the React DevTools suggestion.
 (multi-review, 2026-12-15)
Fixed: the nav link was invisible (MUI Link defaults to primary on a primary AppBar; theme now makes links
inside the AppBar inherit the bar's text color); `gen:api` now has Python write the schema into
`node_modules/.cache/` instead of redirecting stdout into `frontend/openapi.json`, so a failed run leaves nothing
to commit and stdout logging can't corrupt it; added an app-shell test that renders the real router; loading
skeleton has `role="status"`; app retries once instead of three times; Retry shows "Retrying…" while it runs;
dropped a condition that could never be false; typed the 503 test handler.
Skipped: Skeleton `height={48}` (a component prop, not styling), `eslint.config.js` in tsconfig `include`,
`ensureOk` and empty 2xx bodies (no 204 endpoint yet).

## Lessons
- Test the app shell through the real router, not just the page: the invisible link would have shown up in a
  browser check, and the shell test now guards the structure.
- Library defaults collide with themes (Link color on a primary AppBar). Look at the page once before calling
  a UI change done.
