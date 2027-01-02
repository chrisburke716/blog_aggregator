---
name: frontend
description: >
  Conventions and guardrails for this repo's frontend (Vite + React + TypeScript, MUI, TanStack Query,
  TanStack Router, Vitest + React Testing Library + MSW). Load before writing, changing or reviewing anything
  under frontend/, including the T-006 scaffold. Use for "add a page", "new component", "fetch X from the
  API", "frontend test", or any React/MUI work in this repo.
---

The repo owner is newer to frontend work. Follow these rules exactly, keep code boring, and when you deviate
from one, say so and why in the PR. If a rule here turns out wrong in practice, fix this file in the same PR.

## Stack and versions
- Vite + React + TypeScript (5.9: openapi-typescript and typescript-eslint don't support 6/7 yet) with
  `strict: true`. No `any`; use `unknown` and narrow it.
- MUI for every visual element. Style with the theme and the `sx` prop. No CSS files except a minimal
  global reset and KaTeX's stylesheet (math is unreadable without it), no Tailwind, no styled-components, no second component library.
- TanStack Query for all server data. TanStack Router for routes. No Redux/Zustand: server state lives in
  Query, URL state (filters, page, selected feed) lives in route search params, and what's left is local
  `useState`.
- Typed API client generated from FastAPI's OpenAPI schema (`openapi-typescript` types + `openapi-fetch`).
  Never hand-write a type the backend already defines; use `Schemas['Name']` from `api/client.ts`.
  After changing a backend schema, run `make gen-api` and commit `schema.d.ts`.
- ESLint 9 (with `react-hooks` and `jsx-a11y`; jsx-a11y doesn't support ESLint 10 yet) + Prettier. Lint
  warnings count as failures.

## Layout
```
frontend/src/
  main.tsx              # providers: QueryClient, Router, ThemeProvider, CssBaseline
  theme.ts              # the one MUI theme: palette, typography, component defaults
  api/
    schema.d.ts         # generated, never edited by hand (`make gen-api`)
    client.ts           # the openapi-fetch client, `ensureOk`, `Schemas` type
    <resource>.ts       # query keys + hooks per resource: documents.ts, feeds.ts
  router.ts             # builds the route tree; register every new route here
  routes/               # one file per route (code-based TanStack Router: createRoute), __root.tsx = shell;
                        # feeds.tsx = pathless layout (sidebar) around the article list pages; each layout sets its width
                        # pages: / Suggestions, /feeds All feeds, /feeds/$feedId, /articles/$documentId, /graph
  components/           # shared presentational components
  features/<name>/      # components used by one feature only; promote to components/ when reused
  test/                 # setup.ts, server.ts + handlers.ts (MSW), render.tsx (renderWithProviders)
```
Tests sit next to the code: `ArticleList.tsx` + `ArticleList.test.tsx`.

## Data fetching
- Components never call `fetch` or the client directly. They call a hook from `api/<resource>.ts`.
- Each resource file owns its query keys, so cache invalidation has one source:
  ```ts
  export const documentKeys = {
    all: ['documents'] as const,
    list: (params: DocumentListParams) => [...documentKeys.all, 'list', params] as const,
    detail: (id: number) => [...documentKeys.all, 'detail', id] as const,
  };

  export function useDocuments(params: DocumentListParams) {
    return useQuery({
      queryKey: documentKeys.list(params),
      // ensureOk throws a real Error on any non-2xx status (FastAPI errors are `{detail}` objects).
      queryFn: async () => ensureOk(await client.GET('/api/documents', { params: { query: params } })),
    });
  }
  ```
- Mutations invalidate the keys they affect in `onSuccess`
  (`queryClient.invalidateQueries({ queryKey: documentKeys.all })`). No manual cache surgery unless a ticket
  asks for optimistic updates.
- Every view that fetches renders all four states: **loading** (MUI `Skeleton` shaped like the content),
  **error** (an `Alert` with a retry button calling `refetch`), **empty** (a sentence saying what to do next),
  and **data**. Write them as early returns at the top of the component, and test all four.
- Mutations report their outcome too, including the empty one ("nothing to refresh"), not only success
  and failure. A Snackbar or Dialog keeps its content in state separate from `open`, or it goes blank while
  it fades out; test that it still shows its text right after closing.
- A mutation whose server work saves step by step (an import) invalidates in `onSettled`, not `onSuccess`: a
  failure halfway still changed data. Async prep work (reading a `File`) goes inside `mutationFn`, so
  `isPending` and `error` cover it.
- A per-call `mutate(vars, { onSuccess })` callback is dropped if its component unmounts first. Keep the
  mutation in a component that outlives the dialog, and don't let the dialog close while it is pending.
- When a mutation's caller navigates to a page that reads the invalidated query, return the invalidation
  from the hook's `onSuccess` so the mutation waits for fresh data; otherwise the page flashes the old state.
- Undo for an action that takes a row out of the current list: the view that owns the list (outside its
  loading/empty early returns, so it survives the list going empty) shows a Snackbar with an Undo button that
  sends the reverse move. Where the row stays (its toggle button shows the new state), clicking again is the undo,
  so no Snackbar. An Alert with an `action` loses its close button; Escape and `autoHideDuration` still close it.
  MUI Snackbar quirks: ignore `reason === 'clickaway'` (any page click closes it otherwise); key it per notice
  (the hide timer restarts only when `open` changes); lock Undo while a mutation runs and let it fire once.
- A list whose rows disappear on action can empty its last page: a page past the end redirects to the last page.
- A page whose query refetches after mutations (a feed page) checks `error && data === undefined`, not `error`:
  a failed background refetch keeps the loaded page instead of swapping it for the error Alert.
- Retry has two paths. A query that has never had data goes back to `isPending` (with `error` cleared) when
  it refetches, so the loading state shows again. A query that had data and then failed stays in `error`
  while it refetches, so the error view needs its own busy state (`disabled={isFetching}`). Test both.

## State and effects
Follows react.dev's [You Might Not Need an Effect](https://react.dev/learn/you-might-not-need-an-effect)
and [Choosing the State Structure](https://react.dev/learn/choosing-the-state-structure).
- Keep state minimal. Anything computable from props, state or query data is computed during render, never
  stored. Never copy query data into `useState`. Replace contradictory booleans with one status value.
- No `useEffect` to fetch data, derive state or respond to events. Effects are only for syncing with things
  outside React (focus, a third-party widget, a browser API). If you're writing one, say why in a comment.
- Work caused by a user action (a POST, notifying the parent, navigating) goes in the event handler.
- To reset a component's state when an id changes, give it `key={id}`. Don't clear state in an effect.
- Subscribing to a browser API (`matchMedia`, online status): `useSyncExternalStore`, not an effect.
- Every effect cleans up after itself (React runs effects twice in dev to catch this). Never disable
  `react-hooks/exhaustive-deps`; if it complains, restructure the code.
- No `useMemo`/`useCallback` by default; add one only for a measured slow render or a dependency that
  needs a stable identity.

## Components
- Function components with a typed props object. One exported component per file, named like the file.
- Props in, callbacks out. Keep components presentational where possible; the route file wires data hooks
  to them. That keeps most components testable without MSW.
- Lists use a stable id from the data as `key`, never the array index.
- Under ~150 lines per component. Bigger: split by visual section.
- Dates come from the API as ISO strings with a time zone. Format them in one helper (`formatDate`), using
  `Intl.DateTimeFormat`. No date library until one is clearly needed.
- Numbers whose format a decision fixed (scores: "0.86") use `formatScore`, with the locale pinned to `en-US`:
  the system locale would print "0,86" on some machines and break tests.

## Styling and the theme
- All colors, spacing, fonts and radii come from `theme.ts`. In `sx`, use theme values (`color: 'text.secondary'`,
  `p: 2`, `borderRadius: 1`), never hex codes or raw pixels.
- `Typography`'s `color` prop takes `textSecondary`, not `text.secondary`: the dotted path works only inside `sx`, and as a prop it is
  silently ignored (the text stays full strength).
- Colors must pass WCAG AA: 4.5:1 for text, 3:1 for graphics. `theme.test.tsx` checks the theme's pairs; add a row for each new color.
- Change MUI defaults once, in the theme's `components` section, not per usage.
- Layout with `Stack`, `Box` and `Container`; `Grid` only for real grids.
- Desktop-first. Light mode only.

## Article HTML (security)
Feed content is untrusted. The backend sanitizes it with nh3, and the frontend sanitizes again with DOMPurify.
- Exactly one component renders article HTML (`ArticleContent`). It runs `DOMPurify.sanitize` and is the only
  place `dangerouslySetInnerHTML` is allowed. ESLint's `react/no-danger` is on everywhere and disabled for
  that one file. The rule only checks DOM elements (`<Box dangerouslySetInnerHTML>` slips past it), so the HTML
  goes on a plain `<div>` inside the styled `Box`.
- DOMPurify strips `target`, and feed HTML rarely has `rel` or `loading`. So `ArticleContent` adds them in a
  DOMPurify `afterSanitizeAttributes` hook: every `<a>` except in-page `#` links gets `target="_blank"
  rel="noopener noreferrer"` (overwriting whatever the feed had), every `<img>` gets `loading="lazy"`. Images get `max-width: 100%`
  via `sx`.
- After sanitizing, `ArticleContent` tidies the HTML in an inert `<template>` (`features/articles/articleHtml.ts`):
  it resolves relative `href`/`src` against the article's `url` (feeds send them as written on their site; `#`
  and empty values stay as they are), drops Blogger's empty `<p><br></p>` spacers (never a block with an `id`: it can be a footnote target), cuts `<br>` runs to two, and renders LaTeX with KaTeX
  (`$$..$$`, `\[..\]`, `\(..\)`, and `$..$` only when the closing `$` isn't followed by a digit and the span isn't plain
  words with no TeX command, so money stays text; code and `pre` are skipped; TeX that fails to parse stays as text). KaTeX's output is safe to add after
  DOMPurify because it escapes its input and `trust` stays off, so `\href` can't make links.
- Footnote and heading links rely on `id`s surviving both sanitizers (nh3 keeps them since T-042; DOMPurify by
  default). Leave DOMPurify's `SANITIZE_NAMED_PROPS` off: it prefixes ids without rewriting the `#` links.
  Each jump is a normal history entry, so browser Back returns to the reading position.
- Links the app itself renders to external sites also use `target="_blank" rel="noopener noreferrer"`.

## Accessibility
- Semantic elements first: buttons are `Button`/`IconButton`, links are `Link`. No clickable `div`.
- Every `IconButton` has an `aria-label`. Every input has a visible label (`TextField label=...`).
- One `h1` per page, headings in order. Use `Typography variant` for looks and `component` for the
  real element.
- Everything works with the keyboard; never remove focus outlines. Accepted exception: the `/graph` canvas
  (T-034) is mouse-only, since every feed on it is reachable from the sidebar; it carries `role="img"` and an
  `aria-label` saying so.

## Routing
- Route search params (validated with a schema in the route definition) hold filter and pagination state,
  so the back button and shared links work.
- Navigate with the router's `Link` and `useNavigate`, never `window.location` (one exception: links to
  another app, such as `obsidian://`, go through `openExternalApp.ts`). An MUI component that navigates
  (a nav link, a `Tab`) is wrapped once with `createLink` (`NavLink`, Library's `TabLink`), so the URL holds the state.
- Unknown paths render the root route's `notFoundComponent` (`routes/__root.tsx`) inside the shell.

## Testing
Rules are in `docs/testing.md` (colocated tests, test what the user sees, typed MSW handlers, all view
states). Specifics:
- Prefer `getByRole`/`getByText`; `getByTestId` only when nothing else works. Never assert on class names
  or MUI internals.
- `userEvent` for interaction, `findBy...` to wait for async results.
- Handlers live in `src/test/handlers.ts`; override per test with `server.use(...)` for error and empty cases.
- Asserting a loading/pending state: the handler awaits `hold()`'s `wait` (`src/test/hold.ts`), the test calls
  `release()` after the assertion. Never `delay()` for this: under load the state can come and go between polls.
- Timeouts are suite-wide (`findBy`/`waitFor` 3 s in `src/test/setup.ts`, tests 15 s in `vite.config.ts`). Never pass
  a per-test `timeout` to fix a load flake: the cold start hits every file's first test.
- Render with `renderWithProviders` from `src/test/render.tsx`: a fresh `QueryClient` with `retry: false`.
  Both helpers return that `queryClient`, so a test can wait on `getQueryState(key)` when nothing on screen changes.
- Test pages through the real route tree with `renderRoute(path)` from `src/test/render.tsx` (see
  `routes/allFeeds.test.tsx`); components without router hooks render directly with `renderWithProviders`.
- A canvas widget (`/graph`): keep its rules in pure helpers (`features/feeds/graphStyle.ts`) with unit tests, and
  have the route test's library stub render what the props say (nodes as buttons, links as list items with
  their colour/width). Feed the drawing callback and the prop the stub reads from one function, or tests pass
  while the canvas draws something else. When drawing nodes yourself (`nodeCanvasObjectMode="replace"`), still
  pass `nodeVal`/`nodeRelSize` matching the drawn radius: the library places arrowheads and hit areas from them.
- A list whose rows change on action: `fakeDocumentsApi()` from `src/test/fakeDocumentsApi.ts` applies moves and
  honours the list filters and paging, and returns the posted actions.

## Before you finish
- `npm run lint`, `npm run typecheck`, `npm test` pass (and `make check` once it includes the frontend).
- Check the change in the browser (`make dev` + `make dev-fe`). Tests in jsdom never see colors or layout.
- New patterns not covered here: add them to this file.
