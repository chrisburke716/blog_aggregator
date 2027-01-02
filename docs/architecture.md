# Architecture

Status: **v0** (T-004, reviewed 2026-12-12). Stack decisions: [T-002](../planning/tickets/T-002-tech-stack.md).
This doc covers what M2–M3 need. Later features are sketched only to keep v0 from boxing us in.

## Layers

```
Frontend (React) ──HTTP/JSON──▶ API ──▶ Service ──▶ Repo ──▶ SQLite
                                           │
                                           └──▶ Clients (HTTP fetch, LLM later)
```

| Layer | Lives in | Does | Never does |
|---|---|---|---|
| **API** | `api/` | FastAPI routers, request/response Pydantic schemas, dependency wiring, HTTP errors | Touch repos or the DB session directly; business logic |
| **Service** | `services/` | Business logic and orchestration; owns the transaction (`commit`); calls repos and clients | Build SQL; know about HTTP request/response shapes |
| **Repo** | `repos/` | All DB reads and writes via SQLAlchemy; one repo per aggregate (feed, document, …) | Commit; call clients or LLMs; contain business rules |
| **Client** | `clients/` | Thin wrappers around outside systems (feed HTTP fetch, article fetch, LLM, the Obsidian notes folder). LLM calls use the provider SDK directly (no LangChain, D-05); services see only our client | Touch the DB |
| **Ingestion adapters** | `ingestion/adapters/` | Feed-type-specific parsing and backfill (see below) | Touch the DB. They return plain data objects |

Rules:
- Dependencies point one way: api → services → repos/clients. Nothing imports "upward".
- Repos and services return ORM objects. API schemas use `from_attributes` to serialize them. We'll add separate
  domain objects only if the ORM objects start leaking problems.
- **Sync everywhere** (sync SQLAlchemy, `def` endpoints, sync httpx2). Single user plus SQLite means async buys
  little. Parallel feed fetching and LLM calls use a thread pool.
- Session per request via a FastAPI dependency. Background jobs open their own session.

## Repo layout

```
backend/
  pyproject.toml
  alembic/                      # migrations
  src/blog_aggregator/
    main.py                     # app factory, router registration, starts the feed poller
    config.py                   # pydantic-settings
    logging_setup.py            # stdout + rotating data/logs/app.log
    seed.py                     # python -m blog_aggregator.seed [--fixtures] (make seed)
    db.py                       # engine, session factory, SQLite pragmas
    models/                     # SQLAlchemy ORM models
    repos/
    services/
    clients/                    # feed.py: FeedClient over httpx2; notes.py: the Obsidian notes folder
    ingestion/
      discovery.py              # feed links from a page's <link rel="alternate"> (adding feeds)
      links.py                  # a page's <a href> links and the skip rules (link resolution)
      opml.py                   # feed URLs from an OPML export (stdlib ElementTree; importing feeds)
      adapters/                 # generic.py (feedparser); blogger.py (detection, page URLs)
      sitemap.py                # sitemap and robots.txt parsing, path shapes, path dates (backfill)
      archive.py                # archive page candidates and index pages (backfill without a sitemap)
      types.py                  # EntryData, FeedData: what adapters return
      dedupe.py                 # dedupe key: guid -> normalized link -> hash
      content.py                # sanitize (nh3), plain text, stub detection
      extract.py                # article from a web page (trafilatura), for stubs with a real URL
    api/
      deps.py                   # dependency wiring: session -> repos -> services
      routers/
      schemas/
  tests/                        # mirrors src/ (see testing.md)
    fixtures/feeds/             # saved sample feeds: no network in unit tests (also make seed-fixtures)
    fixtures/opml/              # a sample reader export (nested folders, a duplicate, a dead URL)
frontend/                       # Vite + React + TS (layout and conventions: `.claude/skills/frontend/SKILL.md`)
docs/
planning/                       # tracker, tickets; spikes/ holds throwaway scripts (outside lint, tests, CI)
data/                           # SQLite file + logs live here (gitignored)
scripts/                        # ports.sh (per-worktree ports), worktree-init.sh (new-worktree setup), tickets.py (`make tickets`)
Makefile                        # dev / test / lint / check / migrate / worktree-init
```

## SQLite setup
- File at `data/app.db` (path set in config).
- On connect: `journal_mode=WAL` (API reads don't block the scheduler's writes), `foreign_keys=ON`,
  `busy_timeout=5000`.
- Run uvicorn with **a single worker**: the in-process scheduler would duplicate across workers.
- **Datetimes:** every datetime column uses `UTCDateTime` (`models/base.py`). SQLite has no time-zone type, so
  values are stored as UTC and come back timezone-aware. Naive datetimes are rejected on write; use `utcnow()`.

## Data model v0

### Built in M2–M3

**feed**
| column | type | notes |
|---|---|---|
| id | int pk | |
| feed_url | text unique | the actual RSS/Atom URL |
| site_url | text | homepage |
| title, description | text | from feed, editable later |
| adapter | text | `generic` \| `blogger`: set by a refresh from the feed's `<generator>`; `blogger` enables backfill |
| status | text | `active` \| `paused` \| `candidate` \| `removed`. Only `active` feeds are polled (see "Candidate feeds"). `removed` is the soft delete: "remove feed" sets it, articles are kept, feeds are never hard-deleted |
| etag, last_modified | text | HTTP caching for cheap polling |
| last_fetched_at | datetime | drives catch-up-on-startup |
| last_fetch_status, last_fetch_error | text | shown in UI for broken feeds |
| backfill_state | JSON | backfill cursor (Blogger: `next_start`; sitemap/archive: `pending` URLs, `source: archive` for an archive listing, or `unsupported`) and a `done` flag |
| extra | JSON | anything else |
| created_at, updated_at | datetime | |

**document**: one article, whatever its source
| column | type | notes |
|---|---|---|
| id | int pk | |
| feed_id | fk → feed, **nullable**, `ON DELETE RESTRICT` | the feed this article belongs to, if known. For link/web documents this may point at a `candidate` feed, or be null if no feed was found |
| source | text | `feed` \| `link` \| `sitemap` \| `archive` \| `web` \| `manual`: **how we found it**, independent of `feed_id` |
| dedupe_key | text | unique together with `feed_id` (see below) |
| guid | text | as given by the feed, may be junk |
| url | text, indexed, **not unique** | hamel's link-out stubs all share `https://hamel.dev/` |
| title, author | text | |
| published_at, source_updated_at | datetime | NULL when the feed gives none; a feed date before 1900 (Hugo's year-1 placeholder) is parsed as NULL |
| excerpt | text | feed-provided summary/description |
| content_raw_html | text, *deferred* | exactly what we received |
| content_html | text, *deferred* | sanitized (nh3 defaults plus `id`, and `name` on `<a>`, so in-page links have targets; `<noscript>` dropped with its content, since nh3 would keep it as escaped markup text), for display |
| content_text | text, *deferred* | plain text, for LLM input and future full-text search (FTS5) |
| content_status | text | `full` \| `stub` \| `extracted` \| `failed` |
| word_count | int | cheap length signal for the UI and for LLM cost estimates |
| extra | JSON | feed categories/tags, enclosure info, etc. |
| fetched_at, created_at, updated_at | datetime | |

"Deferred" columns are loaded only when asked for, so list queries never pull article bodies.

Conventions (T-008):
- Status-like columns (`feed.status`, `document.source`, `document.content_status`) are `StrEnum`s declared
  with `str_enum(...)` (`models/base.py`): stored as plain strings with no CHECK constraint, so adding a value
  needs no migration, and read back as enum members (a bare `String` column would return plain `str`).
- JSON columns use `MutableDict.as_mutable(JSON)` with default `{}`, so in-place edits
  (`feed.backfill_state["cursor"] = 2`) are saved. Plain `JSON` silently drops them. Only top-level keys are
  tracked: for a nested change, reassign the top-level value or call `flag_modified(obj, "backfill_state")`.
- Articles of `removed` feeds stay in the DB but are excluded from the article list and feed filter (T-010).
  Adding a URL that is already a feed is idempotent (T-012): an `active` one comes back as is; `removed`,
  `paused` or `candidate` flips to `active` (old articles reappear) and is refreshed.

**Candidate feeds:** when a link/web document is ingested (M7/M10), we try to discover its site's feed
(`<link rel="alternate">`, common paths). If one is found, we create a `feed` row with `status=candidate` (not
polled) and point the document's `feed_id` at it. `source` stays `link`/`web`. "Follow this feed" then means:
flip the feed to `active` and run ingestion. The UI does this through `POST /api/feeds` with the candidate's `feed_url` (T-033: Follow feed on
the candidate's `/feeds/$feedId` page, which `GET /api/feeds/{id}` opens for any status). Candidate feeds also let us aggregate suggestion quality per site
before following it (ties into Q-11 feed profiles). When ingestion later sees the same article, it matches the
existing row by URL within the feed, so we don't get a duplicate.

**Dedupe key:** guid, if it is present and isn't just the feed's site URL. Otherwise the normalized URL, if that
isn't the site URL. Otherwise `sha256(feed_id, title, published_at)`. Re-ingesting updates an existing row
(when `source_updated_at` changes) instead of inserting.

### Built in M5 (T-021)

**rating**: long format, one row per (document, dimension, run). History is kept for LLM scores: a re-score adds
a row. My own ratings keep none (T-049): one row per (document, dimension), enforced by a partial unique index,
updated in place and deleted when cleared.
| column | type | notes |
|---|---|---|
| id | int pk | "latest" = highest id per (document, dimension), among `llm` rows |
| document_id | fk → document, `ON DELETE CASCADE` | |
| dimension | text | `relevance:<topic key>` now; `sensationalism`, … later. A new dimension needs no migration |
| score, scale | float, text | `scale=prob`: a 0-1 probability (Decisions API predicate). `scale=binary`: my label, 1 = applies, 0 = wrong topic |
| label | text | display name, on my labels only; a label exists while some row carries it |
| rationale | text | null for Decisions API scores (it gives none) |
| rater | text | `llm` \| `user` (`classifier` later). **My own ratings go in the same table**, so comparing LLM scores with mine (M9 evals) is a single join |
| model, prompt_hash | text, fk → prompt | what made the score |
| created_at | datetime | |

**Labels** (T-049, `services/label.py`) are my ratings on `relevance:<key>`. The key is what I typed, ignoring case
and extra spaces, with `_` between words; a key matching a topic's key or name in `relevance.toml` is that topic. To
promote a label to a scored topic, use the label's key as the topic's `key`, so its ratings line up. Labels never
change scores or `priority`: `RatingRepo.latest` and `latest_by_document` read `llm` rows only.

**prompt**: `hash pk, name, template, created_at`. See "Prompt versioning" below.

**document.priority** (float, indexed): max over the latest score of each topic currently in
`prompts/relevance.toml`, recomputed whenever the article is scored. NULL = unscored; sorts last.

**Article state** (M6, T-027): columns on `document`, not a separate table (one state per article, single
user): `triage` (`new` | `saved` | `dismissed`, default `new`), `triaged_at` (last move to saved/dismissed; null
iff `new`), `done_at` (finished reading) and `opened_at` (signal only, never shown; set by an explicit POST, not
by reading the detail). Only `DocumentService.act` writes them; ingestion leaves them alone. Triage moves are a
table in the service (save: new; dismiss: new, saved; unsave: saved; undismiss: dismissed; anything else is
`InvalidMoveError`). Done and opened are independent of triage and idempotent. No index yet (~1.3k rows). No
favorite flag: that's a user rating. States and views: [planning/views-and-states.md](../planning/views-and-states.md).

- **LLM cutoff** (M4, M5, Q-13): automatic summaries and scoring only for documents with `published_at` on or
  after 2022-11-01. Older and undated documents (`published_at` NULL) are processed on demand only. Ingestion
  has no cutoff. Exception: linked articles (`source=link`) are scored whatever their date (M7).

**Topic relevance scoring:** `ScoringService` sends one OpenAI Decisions API call per article
(`clients/decisions.py`, model `gpt-6-luna`), one predicate question per topic, over the title plus the first
8,000 chars of `content_text` (the excerpt for stubs). Runs after every poller tick on unscored articles in the
cutoff window, asking each article only the topics it has no score for (a topic already scored is never asked
again automatically), after recomputing `priority` from stored scores so a removed topic stops counting. It's off (with a startup warning) when `BLOG_AGG_OPENAI_API_KEY` is unset. `make score` covers
backfill: other topics, `--outdated` prompt versions, and `--pre-cutoff` articles. It prints a count and a cost
estimate and asks before running. The decision client is not a general chat client: T-024's summaries get their
own.

### Built in M7 (T-031)

**document_link**: one row per (linking document, distinct URL); both the link graph and the resolver's queue.
| column | type | notes |
|---|---|---|
| id | int pk | |
| from_document_id | fk → document, `ON DELETE CASCADE` | unique together with `url` |
| url | text, indexed | normalized (`normalize_url`) |
| status | text | `pending` (not resolved yet) \| `article` \| `no_feed` \| `not_article` \| `skipped` \| `failed` |
| target_document_id | fk → document, nullable, `ON DELETE SET NULL`, indexed | set when `article` |
| created_at, updated_at | datetime | |

**document.links_extracted_at** (datetime): set when the article's links were read; null = not yet. Feed
citations (T-034) are a query over `document_link`: linking document's feed → target document's feed.

### Sketched, not built (to check that v0 fits)

- **document_analysis** (M4): `document_id, kind (summary | why_care | topics), payload JSON, model,
  prompt_hash, created_at`.
- **Dedupe for feedless documents** (later, M10 web search at the earliest): M7 ignores links without a feed, so
  every document still has a feed. If feedless documents arrive: SQLite treats NULLs in a unique constraint as
  distinct, so `(feed_id, dedupe_key)` doesn't dedupe them. Add a partial unique index in a migration:
  `Index("uq_document_dedupe_key_no_feed", "dedupe_key", unique=True, sqlite_where=Document.feed_id.is_(None))`,
  and widen `DocumentRepo.get_by_dedupe_key` / `get_by_url` to accept `feed_id=None` (`.is_(None)`).
- **Suggestions:** probably **a query, not a table**. A suggestion = a document (from a feed, link or web) that
  is untriaged and not done, ranked by its ratings. Followed-feed articles are included. Add a table only if suggestions need their own
  lifecycle.
- **Feedback:** covered by `rating` (rater=`user`) plus the article state columns. Add a `feedback` table for free-text
  notes when needed.

## Ingestion flow

```
poller tick (if stale) / POST /feeds/{id}/refresh / POST /feeds/refresh (all active)
  → IngestionService.refresh(feed)
      → FeedClient.fetch(feed_url, etag, last_modified)      # 304 → done
      → adapter.parse(response) → [EntryData]                # pure, fixture-testable
      → for each entry: compute dedupe_key → repo upsert
          → content.process(entry): sanitize + text; detect stub
              → stub with a real article URL → fetch + trafilatura → `extracted` or `failed`
              → stub with only the site URL → look its title up in the site page's links (once per refresh);
                found → that URL, then fetch + trafilatura as above; not found → keep as `stub`
          → a stored `stub` is reprocessed the same way on every refresh
      → update feed fetch status → commit (the only write: see Concurrency)
```

- **Content:** `content:encoded` (feedparser `content`) is the post. Without it, a description of 150+ words of
  text is taken as the post (`FULL_DESCRIPTION_WORDS`; hamel.dev puts whole posts there, its stubs are one line);
  a shorter one is a stub's excerpt. A stub whose URL isn't the site URL gets its page fetched once and
  trafilatura's article HTML, sanitized like feed content (`ingestion/extract.py`); the feed's excerpt is kept.
  `failed` (fetch error or no article found) is not retried. A stub whose only URL is the site URL (hamel's talks and
  notes) gets its URL from the site page's `<a>` whose text is exactly the entry's title (`discovery.title_links`), off-site
  links included; the dedupe key stays the feed's, so nothing duplicates.
- **Adapters:** parsing is `generic` (feedparser, any RSS/Atom) for every feed. A refresh sets
  `feed.adapter = "blogger"` when the feed's `<generator>` says Blogger (custom domains included); that enables
  Blogger pagination backfill. Every other feed backfills from its site's sitemap (T-040), else its archive page (T-041).
- **Backfill** is a separate, resumable operation that never runs inside a normal refresh:
  `POST /api/feeds/{id}/backfill`. A Blogger feed fetches `start-index`/`max-results=150` pages from
  `backfill_state.next_start` until a page adds no new documents (or the feed is removed) (the end, or a server ignoring `start-index`), upserting like a refresh and committing the cursor after each
  page. It runs inside the request (murat: 6 pages); a failed page is a 502, and the next call resumes there.
  Once `done`, it fetches nothing. Any other feed backfills from its sitemap (`ingestion/sitemap.py`, T-040):
  the first call reads `Sitemap:` lines in robots.txt (else `/sitemap.xml`), follows sitemap indexes, and lists
  into `backfill_state.pending` the URLs that share a path shape (host, first segment with digits as `0`,
  depth) with one of the feed's documents, aren't held already (`page_key`: `//`, `index.html` and trailing
  `/` ignored), and aren't dated by their path before the 2022-11-01 cutoff. Each call then fetches the next
  `SITEMAP_BATCH` (50) and stores, as `source=sitemap`, the pages that extract as an article (150+ words) with
  a trafilatura date from the cutoff on; the rest are dropped, one try each. `lastmod` is ignored (often the
  site's build date). A stored post also points every non-`article` link row for its URL at itself. When no
  sitemap URL is post-shaped (or there is no sitemap), the listing comes from the archive page instead
  (`ingestion/archive.py`, T-041): the home page's same-host links whose path contains `archive`, then
  `/archive/` and `/archives/`; the first whose links, plus those of its index pages (same-host, not
  post-shaped, not path-dated before the cutoff, a trailing year included: `/2007/`; at most 100), include a
  post-shaped one (a home link shaped like a post isn't a candidate; one that lands on the home page
  is skipped; 100 archive and index fetches per listing in all). Its posts are stored as `source=archive` by the same batch loop. Neither is
  `{"done": true, "unsupported": true}` and a 409; a 404 archive page, and any failed home or index page, is skipped; any other sitemap or
  archive failure is a 502 and retried. No home-page or `page/2` crawl: a 2026-12-29 probe found 311 of 1,226
  feeds with neither (246 list posts on their home page, 36 paginate), all suggested except thorstenball.com
  (whose home page lists none); revisit when a followed feed needs it. A
  feed with no documents yet waits for its first refresh (no shapes to match). The poller continues every
  unfinished `active` feed's backfill each tick (after its refreshes), so new and existing feeds load their
  archive in the background and a failure is retried on the next tick.
- **Scheduling (T-019):** `poll_feeds` (`services/polling.py`), a daemon thread started by the app (`BLOG_AGG_POLL_FEEDS`, off in tests
  and on the QA stack), ticks every 5 min (`TICK`), first at startup: it refreshes `active` feeds not fetched
  within `BLOG_AGG_POLL_INTERVAL_MINUTES` (default 60), then continues backfills. A plain thread, not APScheduler:
  one fixed job needs no scheduler. Each tick then resolves links (T-031) and scores (T-021), each in its own
  try, so one failing doesn't stop the next. Ticking more often than the interval keeps a feed at most interval + 5 min
  old and catches up soon after the laptop wakes. While the laptop is off nothing runs, so a feed with a short
  window (hamel: 20 items) can miss posts if we stay offline long enough. Acceptable. Shutdown sets a stop event:
  feeds and backfill pages not yet started are skipped, so exit waits at most for the fetches in flight.
  `make dev` runs one worker, so one poller.
- **Manual refresh:** `POST /api/feeds/{id}/refresh` (409 for `removed` feeds, 502 when the fetch or parse fails,
  with the error stored on the feed). `POST /api/feeds/refresh` (the UI's Refresh button) refreshes every
  `active` feed in parallel and returns 200 once all are done, with one result per feed, failures included.
- **Concurrency:** refresh all, the poller's refreshes and backfills, and OPML import run one feed per worker on
  a thread pool (`services/parallel.py::map_in_sessions`, 8 workers, one session per worker on the caller's
  engine). SQLite allows one writer, so a refresh runs with `no_autoflush` and `DocumentRepo.add` doesn't flush:
  nothing is written until its commit, never while it waits on the network (article pages, 30s timeout each),
  which would hold the write lock and make other writers fail after `busy_timeout` (5s). A per-feed lock keeps
  two refreshes or backfills of one feed from racing on the `(feed_id, dedupe_key)` insert; a backfill takes it
  per page, after the fetch, so a refresh of that feed never waits for a whole backfill. File SQLite engines have
  no connection cap (`max_overflow=-1`): every worker holds a connection through its network waits. An
  unexpected error in a refresh is rolled back and still recorded on the feed (`last_fetched_at`, `error`), so
  the poller doesn't retry it every tick.
- **Adding feeds (T-012):** `FeedService.add` fetches the URL; if it isn't a feed, it tries the page's
  `<link rel="alternate">` RSS/Atom links in order (`ingestion/discovery.py`, resolved against the page's URL
  after redirects, normalized with pydantic `HttpUrl`) and takes the first that parses. It then looks the feed
  URL up again (an existing feed is returned, not duplicated), creates the feed and runs a normal refresh (so the
  URL is fetched twice). URLs match existing feeds exactly. `make seed` still adds the murat feed for dev.
- **Importing feeds (T-018):** `FeedService.import_opml` sends every `<outline xmlUrl>` (any depth, de-duplicated,
  file order) through `add` on the thread pool, each in its own session, rows in file order, still inside the
  request. A feed's failure
  (not http(s), no feed found, fetch failed, or any unexpected error, rolled back) is a `failed` row and the rest
  continue; removed feeds are re-followed like a manual add. The stdlib parser (expat >= 2.4.1) refuses entity
  bombs and external entities, so no `defusedxml`. Two outlines resolving to one feed (a homepage and its feed
  URL) race on the unique `feed_url`; the loser's `add` rolls back and runs again, finding the feed
  (`already_following`).
- **Link resolution (T-031):** `LinkService.run`, each poller tick after refreshes and backfills, before
  scoring (`services/polling.py`). First order only: links come from articles of `active` feeds published on or
  after 2022-11-01 with `links_extracted_at` null, so the first run is the backfill and later ticks see only new
  articles. *Extract* (no network, one commit): each article's `<a href>`s (`ingestion/links.py`), one row per
  distinct normalized URL, settled on the spot when it can be: a URL already a document (matched with or without
  a trailing slash) → `article`; skip list (domain or subdomain), non-HTML extension, empty path, `/`, a path
  ending in `/blog`, or the linking article's own host (`www.` ignored) → `skipped`; a URL resolved before →
  that result (never fetched twice); else `pending`. *Resolve*: pending URLs grouped by host, one host per
  worker on `map_in_sessions`, so at most one request per host at a time; each URL commits on its own, and a
  stopped pass leaves the rest `pending` for the next. Per URL: fetch (error → `failed`, final); final URL
  already a document → `article`; trafilatura extract under 150 words → `not_article`; no feed via the page's
  `<link rel="alternate">`, then the site root's (`services/discovery.py`) → `no_feed`; else the feed by URL or
  a new `candidate` feed (title and site URL from the feed; never polled), and under that feed's lock a
  `source=link` document: the feed's entry for that URL (the feed's dedupe key and content) or, when the URL
  isn't in the feed, the extract with trafilatura's title, author and date (else undated), keyed by the URL. An
  existing feed is reused whatever its status. Any unexpected error on a page is `failed`, so it isn't retried.
  A URL resolved to an article also points every other non-`article` row for it (own-site skips included) at
  the document, the same rule as backfill (T-041).
  Following a candidate: a refresh whose entry misses on dedupe key adopts the feed's `source=link` (or
  `sitemap`, `archive`) document with that URL (its key becomes the feed's), so nothing duplicates.
- **HTTP:** one `FeedClient` over `httpx2` per app (also Starlette's TestClient dependency, so one HTTP
  library), with conditional GET (ETag / Last-Modified).

## Prompt versioning (built in T-021)
Prompts live as files in git, so git remains the source of truth for editing and history. Git alone can't say
which *database row* came from which prompt, though. So:
- When an LLM call runs, compute `prompt_hash` = short sha of (prompt name + template text). This is automatic,
  with no manual version bumping.
- On first use, upsert the template into the `prompt` table under that hash. Every rating/analysis row stores
  `prompt_hash` and `model`.
- Topic relevance (`prompts/relevance.toml`, `services/topics.py`): each topic is its own prompt, named
  `relevance:<key>` and hashed with the shared template rendered in. Editing one topic re-versions only
  that topic.
- That enables queries like "scores from the old vs new relevance prompt", "re-run only rows on an outdated
  prompt", and eval comparisons, without digging through git history.
- No prompt registry or hub (e.g. LangSmith's) for now. Revisit at D-06.

## API conventions
- All routes under `/api`. Plural resources: `/api/feeds`, `/api/documents`.
- List endpoints are paginated (`limit`/`offset` to start) and return list-shaped schemas without article bodies.
  A page is `{items, total}` (`GET /api/documents`: newest first by `published_at`, falling back to `created_at`,
  then `id`; `sort=priority` puts the highest `priority` first, unscored last, ties newest first; `sort=triaged` /
  `sort=done` put the latest `triaged_at` / `done_at` first). Filters `triage=`, `done=<bool>`, `scored=<bool>`
  `followed=<bool>` (and `feed_id`) combine with AND and apply to `total` too: Suggestions is `triage=new&done=false&scored=true`,
  Library (`/library`, `?tab=done`) Queue `triage=saved&done=false&sort=triaged`, Done `done=true&sort=done`. Each list item
  carries `top_topic` (name and score of its highest current topic, ties to the earlier topic in the file; null
  when unscored), loaded for the whole page in one rating query; the detail has the full `scores` instead. Documents of `removed` feeds are hidden from the list and the `feed_id` filter but still open by id.
  `followed=true` keeps only followed feeds' articles (All feeds, `/feeds`), `false` only `candidate` feeds' (linked
  articles); unset, Suggestions, Library and a candidate's `feed_id` page include linked articles (T-032). Every
  summary carries `feed_status`. The detail adds `links` (resolved articles it links to, in page order; links extracted before T-032 in URL order) and
  `linked_from` (articles linking to it, newest first) as summaries, from `document_link` rows with
  `status=article`, the same removed-feed rule applied.
  Exception: `GET /api/feeds` is a plain unpaginated list (one user follows tens of feeds), the feeds I follow:
  not `removed`, not `candidate`. `POST /api/feeds` is 201 for a new feed, 200 for an existing one, 422 when
  no feed is found, 502 when the fetch fails (following a candidate is this call with its URL); `GET /api/feeds/{id}`
  returns any feed, candidates and removed ones too (404 unknown); `DELETE /api/feeds/{id}` is a soft delete (204,
  idempotent). `GET /api/feeds/candidates` is unpaginated too (hundreds, growing by tens a month): every
  `candidate` feed with `articles`, `saved` (`triage=saved`) and `cited_by` (distinct followed feeds with an article
  linking to one of its), most saved first, then most cited, then most articles. `GET /api/feeds/graph` is
  unpaginated (~400 nodes): `nodes` are every followed feed, linked or not, plus `candidate` feeds with `cited` ≥ 2
  (candidates cited once are most of them and bury the rest), each with `cited` (articles from other feeds linking
  to theirs); `edges` (only into those nodes) are (`source`, `target`, `articles`: distinct linking articles), from followed feeds only, no
  self-links, removed feeds left out at both ends.
  `POST /api/documents/{id}/{action}` (`save`, `dismiss`, `unsave`, `undismiss`, `done`, `undone`, `opened`)
  returns the updated summary (with `triage`, `triaged_at`, `done_at`); 404 unknown id, 409 a disallowed triage
  move, 422 an unknown action.
  `PUT /api/documents/{id}/labels` takes `{"label": "<key or name>", "applies": true | false | null}` (null clears;
  the label is in the body because it may contain `/`) and returns the article's labels, which the detail also
  carries as `labels`, apart from `scores`. 404 unknown article, 422 blank or over 50 characters. `GET /api/labels`
  is the picker's list, unpaginated: every current topic, then my labels that apply to at least one article.
  `POST /api/feeds/import` takes `{"opml": "<file text>"}` (JSON, not multipart; 1,000,000 chars max) and
  returns 200 with one `added`/`already_following`/`failed` row per feed, or 422 when the text isn't OPML.
- Document detail exposes only the sanitized `content_html`; raw HTML and plain text stay internal.
  The article page sanitizes it again (DOMPurify) and resolves relative links and images against the document `url`, renders math
  and tidies Blogger spacing at display time
  (frontend skill, "Article HTML"), so stored HTML stays as ingested.
- The frontend gets a typed client generated from FastAPI's OpenAPI schema (`openapi-typescript` + `openapi-fetch`; see the frontend skill). `make gen-api` regenerates
  `frontend/src/api/schema.d.ts` from `create_app().openapi()` without a running server; the file is committed.
  In dev, Vite on :5173 proxies `/api` to the backend on :8000 (other worktrees: their own ports from
  `scripts/ports.sh`, which the Makefile passes to both).

## Article notes (Obsidian, T-048)
The article page's Notes button calls `POST /api/documents/{id}/note`, which finds the article's note or creates it and
returns `{obsidian_url}` (404 no such article, 503 when the folder isn't set or can't be used, with a readable
`detail`). The app opens that link in the same tab. Notes live only in the vault: nothing about them is in the DB.
- **Folder:** `BLOG_AGG_NOTES_DIR`, reserved for article notes. The app never creates it. A worktree's `make dev` uses
  its own `data/notes` and `/qa` its temp folder, because a worktree's article IDs can mean other articles in main.
- **Identity:** the file name ends in `(a<id>).md` (`How to build an agent (a1234).md`), searched for by name through the
  folder's visible subfolders. Renames that keep the ID and moves inside the folder are fine; otherwise the next
  click creates a second note. IDs belong to one database: if main's `data/app.db` is ever rebuilt from scratch,
  move the old notes away first. Note contents are never read: iCloud would download each offloaded one.
- **Content:** YAML properties only (`title`, `author`, `published`, `url`, `app`, `article_id`), written once. An
  existing file is never changed. `app` always points at main's frontend (`http://localhost:5173`).

## Logging
- stdlib `logging`, configured once at startup: stdout plus a rotating file at `data/logs/app.log` (a few files
  of ~5 MB). `BLOG_AGG_LOG_LEVEL` sets the level, `BLOG_AGG_LOG_DIR` the folder. `configure_logging` swaps only
  its own handlers, so pytest's and uvicorn's survive.
- Logs are for debugging (tracebacks, HTTP details). Anything worth querying or showing in the UI goes in the
  DB instead: feed fetch status/errors on `feed`, model and prompt on rating/analysis rows.

## Config & secrets
- `pydantic-settings` reads env vars and `.env`. `.env.example` is committed, `.env` never is.
- LLM keys arrive in M4. Nothing secret is needed before then.

## Testing
See [testing.md](testing.md). Short version: real temp SQLite for repos, fixture feeds with no network for
ingestion, services tested with real repos plus fake clients, `TestClient` for the API; Vitest + React Testing
Library + MSW on the frontend. Tests are kept separate from LLM evals (M9).
