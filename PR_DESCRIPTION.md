# T-013: Feeds view: sidebar, per-feed pages, add and remove feeds

## Why
The feeds API (T-012) could add, list and remove feeds, but the UI only showed one merged article list with no way to manage feeds or read one feed. This builds the first slice of the Feeds view from `planning/views-and-states.md`. It is frontend only: no backend or schema changes.

## Key decisions
**One feed's articles live at `/feeds/$feedId`, not `/?feed=`.** Q-07 settled per-feed pages; the page is where remove, fetch errors and later the feed's LLM profile go. It reuses the same `ArticlesView` and `GET /api/documents?feed_id=`, and `?page=` stays a query param.
**A pathless layout route holds the sidebar.** `routes/feeds.tsx` wraps `/` and `/feeds/$feedId` in an `lg` container with a 240px sidebar; the root shell no longer sets a width, so the article and not-found pages pick `md` themselves.
**A feed page looks the feed up in the followed-feeds list.** There is no `GET /api/feeds/{id}`, and the list is small and already cached for the sidebar. An unknown, removed or malformed id all show "You don't follow this feed".
**`useAddFeed` reads the response itself instead of `ensureOk`.** It needs the 201/200 split ("Following X" vs "Already following X") and the API's string `detail`; FastAPI's validation list becomes "Enter an http(s) URL".
**Dialog bodies unmount on close.** Reopening the add or remove dialog starts with an empty field and no old error, with no reset effect.
**Remove asks for confirmation, with no undo.** Removal is soft and re-adding brings the articles back; undo would mean re-adding and refetching the feed.

## Cross-cutting
- Nav "Home" is now "Feeds", the list heading "All feeds", matching the view names.
- `ArticleList` has `aria-label="Articles"` so tests and screen readers can tell it from the sidebar.
- The sidebar's lists are `div`s of links, not `ul`s (a `ul` may only hold `li`).

## Out of scope
A refresh button for each feed, pause/resume (no API), linking the article page's feed name to the feed page, a separate manage-feeds page, OPML (T-018).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
