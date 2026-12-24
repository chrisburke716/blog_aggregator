---
id: T-038
title: "Show background feed fetching after Follow / Add feed"
milestone: —
status: todo
blocked_by: []
---

## Problem
Found in T-033's walkthrough (2026-12-24). Following a feed (or adding one) runs the whole first fetch inside
`POST /api/feeds`: `FeedService.add` marks the feed active, commits, then calls `IngestionService.refresh`, which
fetches the feed and each stub article's page. That took ~40 s for OpenAI Developers (107 articles).
- On the page, the button says "Following…" for the whole wait. Nothing says why or for how long.
- Navigate away and back mid-request: the feed already reads `active`, so the page shows Remove feed and looks
  finished while articles are still being fetched. The new button doesn't know the request is running
  (`useMutation` state lives in the unmounted component). Nothing tells you more articles are coming.
- Add feed has the same wait behind its dialog; OPML import runs it per feed.

## Goal
Make it clear what is still happening and what will happen: the feed is followed now, its articles are being
fetched in the background, that can take a minute or two, and the list fills in when it's done.

## Scope (to settle at /plan-ticket)
- A fetch state the UI can read after a reload or navigation, so the page doesn't depend on the original request.
- Feed page: while the first fetch runs, a notice like "Fetching this feed's articles. This can take a minute
  or two; they'll appear here when it's done". The article list refreshes when it finishes. Show the fetch
  error if it fails.
- Sidebar: a small "fetching" hint on that feed.
- Follow and Add feed both return as soon as the feed is followed, instead of after the fetch.

### Open points (draft, with leans)
1. **Where the fetch runs.** (a) Backend: `POST /api/feeds` returns right after the commit; the first refresh runs
   on the existing thread pool / poller machinery; the feed exposes a fetch state (e.g. `fetching: bool`, or a
   `pending` `last_fetch_status`). (b) Frontend only: keep the long request, add explanatory text, and use
   `useMutationState` so a remounted page still sees it as pending. This doesn't survive a reload, and the
   request still blocks. **Lean (a).** The UI then reflects server state, and it fixes the Add feed dialog too.
2. **How the UI learns it's done.** Poll `GET /api/feeds/{id}` (and the feed's documents) every few seconds while
   fetching, with TanStack Query `refetchInterval` set only while the fetch state is on. **Lean: poll.** One user,
   local app, and no websockets in the stack.
3. **Concurrency.** The poller and a background first fetch must not refresh the same feed at once (CLAUDE.md:
   the scheduler runs once, in a single worker). Check how `poll_feeds` picks feeds and whether a per-feed guard
   is needed.
4. **Applies to OPML import?** Import already fans out on the thread pool. **Lean: out of scope** unless (a)
   makes it free.

## Out of scope
- Progress percentages or per-article progress.
