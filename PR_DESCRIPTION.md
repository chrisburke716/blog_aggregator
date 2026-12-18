# T-012: Feeds API (add, list, remove)

## Why
Feeds could only come from `make seed`. This adds the backend for managing feeds by hand (T-013 builds the UI on it): paste a feed URL or a blog's homepage, see the feeds you follow, remove one.

## Key decisions
**Adding is idempotent.** An already active feed comes back with 200 and no fetch; a `removed`, `paused` or `candidate` feed turns `active` again, with its old articles, and is refreshed. A new feed gets 201, so the UI can still say "already following". Settled at the plan gate: adding twice isn't an error for one user.

**Homepage discovery reads `<link rel="alternate">` only.** When the URL doesn't parse as a feed, the first RSS/Atom alternate link on the page is fetched and must parse. No probing of `/feed` or `/rss.xml` (`shortcut:` comment), stdlib `html.parser`, no new dependency.

**Initial ingestion reuses `IngestionService.refresh`.** The refresh lock, error recording and commit come for free, at the cost of fetching the URL twice when adding (`shortcut:` comment).

**`GET /api/feeds` lists the feeds you follow: not `removed`, not `candidate`.** Paused feeds stay, so it matches the article list (and the `/qa` fixture feeds show). It is a plain list, not paginated: an exception to the API convention, recorded in architecture.md.

**Remove is the T-008 soft delete.** `DELETE` sets `status=removed` (204, idempotent); articles stay and polling stops.

**Errors:** 422 for a non-http(s) URL or a page with no feed, 502 when the fetch fails (as refresh does). The service wraps the client's fetch error so the router doesn't import from `clients/`.

## Cross-cutting
- `frontend/src/api/schema.d.ts` regenerated.
- New tickets: T-018 (OPML import, split out of this one) and T-019 (scheduled polling and parallel refresh, carrying T-011's sequential-refresh shortcut).
- T-017 carries adapter detection at add time; new feeds get `generic`.

## Out of scope
URL normalization beyond pydantic's (http vs https, trailing slashes); the frontend (T-013).

🤖 Generated with [Claude Code](https://claude.com/claude-code)
