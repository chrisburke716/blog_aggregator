# Testing

How this project is tested and why. Architecture context: [architecture.md](architecture.md).

## Principles
- **Tests check that the code is correct. Evals check that LLM output is good.** These are kept separate:
  - **Tests** are fast and give the same result every run. They use no real LLM and gate every merge (`make check`).
  - **Evals** use the real LLM, cost money and vary between runs. They are never part of `make check`. They
    arrive in M9, are pass/fail, and are built from real feedback data rather than synthetic data.
- **Test behavior, not implementation.** Test each layer through its public methods. A refactor that keeps
  behavior the same should not break tests.
- **No network in tests.** External data (feeds, article pages, LLM responses) comes from saved fixtures or
  fake clients.
- **Real database, never mocked.** SQLite is a temp file per test: fast and realistic.
- **Every bug fix adds a test that would have caught it.**
- **Keep the suite fast:** a few seconds, so it gets run constantly by you and by agents.
- **No coverage target.** Check coverage occasionally to find code with no tests at all.

## Tests first
New behavior is built test-first (decided 2026-12-16, trial starting with T-008):
- The ticket's `## Plan` lists its tests as behaviors ("removing a feed keeps its articles"), not file names.
  Those are reviewed at the plan gate and are the tests written first.
- Per plan step: write its tests, run them, and check they fail **for the right reason** (the missing
  behavior, not an import error or a typo). Then write code until they pass.
- Note the red run in the ticket's `## Build log` (test names and the failure in a line), so the red step is
  visible.
- Assert the type a value promises, not just equality: a `StrEnum` equals its plain-string value, so
  `status == FeedStatus.ACTIVE` passes even when the column returns `str`. Use `is` for enum members.
- A test that passes before the code exists is fine when it guards against over-constraining ("two documents
  may share a URL"); mark it as a guard in the plan so its early pass isn't surprising.
- Pure declarations and config (an ORM model's columns, a settings field) need no test of their own: the
  behavior tests that use them cover them.

## Backend (pytest)

### Layout
One `tests/` folder (outside the package) mirroring `src/blog_aggregator/`:

```
backend/tests/
  conftest.py          # shared fixtures: settings, engine, session, client, data helpers
  fixtures/feeds/      # saved sample feeds (real ones trimmed, or hand-made to a real feed's shape)
  fixtures/opml/       # a sample OPML reader export
  fixtures/pages/      # web pages for extraction and site-page lookups (hand-made to a real site's shape)
  repos/  services/  api/  clients/  ingestion/  models/
```

`test_health.py` stays flat as the reference slice, and modules at the package root (`config.py`,
`logging_setup.py`, `main.py`) get flat tests too, as does `scripts/tickets.py` (`test_tickets_script.py`); everything else goes in its layer's folder (started in
T-008: `models/`, `migrations/`, `repos/`). The folders have no `__init__.py`, so test file names must be unique
across folders.

### What each layer's tests look like
`tests/test_health.py` has one example test per layer.

| Layer | How | Weight |
|---|---|---|
| Repos | Real temp SQLite via the `session` fixture | Many |
| Services | Real repos + **fake clients** (feed fetcher, LLM). Assert on results and on what was committed | Most |
| Ingestion adapters / content | Pure functions over fixture files from `tests/fixtures/` | Many: every source quirk gets one |
| API | `TestClient` (`client` fixture) over a temp DB. Check wiring, status codes and response shape, not business logic again | A few per endpoint |
| Models | Custom column types and constraints (e.g. `UTCDateTime` round trip) | As needed |
| Migrations | Upgrade a fresh DB to head; **drift check**: models and migrations must match (added in T-008) | 2 tests |

### Conventions
- **Test data:** factory fixtures in `conftest.py`: `make_feed(**overrides)`, `make_document(feed=None,
  **overrides)`. They add and flush a valid row with unique defaults; pass only what the test cares about. No
  factory library. Tests can't import from `conftest.py`, so annotate them as `Callable[..., Feed]`.
- **Fake HTTP:** feeds and pages are served through `httpx.MockTransport` handlers. `blogger_archive(total,
  fail_at=, seen=)` in `conftest.py` is a paginating Blogger feed, for backfill tests. `FakeWeb(pages)` serves
  a dict of URL → body (a `str` value redirects there, anything else 404s) and records `requested`, for tests
  that assert what was or wasn't fetched (link resolution, feed discovery).
- **Threads** (pool, poller, per-feed locks): force the interleaving with `threading.Barrier` / `Event` in the
  fake HTTP handler (a barrier that breaks when work runs sequentially), never with sleeps; join with a timeout.
  Each thread opens its own session from the `session_factory` fixture. Code that writes in pool workers
  leaves the test's session stale: `session.expire_all()` before asserting. Polling tests run one tick with an
  Event whose `wait` returns True (`tests/services/test_polling.py`).
- **Data migrations** get a test that upgrades to the revision before, inserts rows, upgrades to head and checks
  them (`test_t017_migration_clears_cached_headers_so_feeds_refetch`).
- **Migration drift check:** `tests/migrations/test_migrations.py::test_models_match_migrations` fails when a
  model changed without a migration. Fix: `uv run alembic revision --autogenerate -m "..."`, then read it.
- **Swapping a dependency** in API tests: `client.app.dependency_overrides[get_x_service] = ...`
  (see `test_api_health_returns_503_when_unhealthy`).
- **Test-only ORM models** use their own `DeclarativeBase`, never the app's `Base`, so they don't pollute the
  metadata Alembic compares against (see `tests/models/test_models.py`).
- **Ingestion quirks** from [T-003](../planning/tickets/T-003-feed-content-spike.md) each become a fixture
  test: Blogger pagination, hamel's link-out posts that share a guid/link, dedupe on re-ingest, truncated
  content.
- **LLM code** (M4+) is tested with a fake LLM client that returns canned responses. These tests check
  prompt assembly, parsing, error handling and what gets stored, not output quality (that's evals).

## Frontend (Vitest)
- **Vitest + React Testing Library + MSW.** Tests live **next to the code** (`ArticleList.tsx` +
  `ArticleList.test.tsx`), the usual convention for Vitest/React.
- Test what the user sees and does (text, roles, clicks). Avoid testing component internals.
- MSW fakes the API at the network layer. Handlers return data shaped like the generated API types.
- To assert a loading or pending state, hold the response open with `hold()` (`src/test/hold.ts`) and
  release it after the assertion. A `delay()` races the assertion under load.
- Timeouts are raised for the whole suite: `findBy`/`waitFor` wait 3 s (`src/test/setup.ts`), a test 15 s
  (`vite.config.ts`), because the first test in a file pays a cold start that takes seconds on a loaded machine.
  Don't raise one test's timeout to fix a load flake; it moves to the next file's first test.
- Every data-fetching view gets tests for its loading, error and empty states.
- Playwright end-to-end tests later, only if needed.

## Manual QA
Each ticket lists checks to try in the running app or against the API (`## Manual QA` in the ticket), run
after review and before merge, in two lists: a short happy-path `### Walkthrough` the user runs to see what was
built, and `### /qa checks` for everything else, which Claude runs. They cover what automated tests can't: real layout and colors, the real
backend and data, and flows across pages. `/qa` (`.claude/skills/qa/`) runs the `/qa checks`: an isolated stack (:8100/:5273 in the main checkout, its own ports and temp dir in each other worktree, from
`scripts/ports.sh`) with a temp DB, `curl` for the API, a headless Playwright browser (a frontend dev dependency) for the UI, with
screenshots and the console as evidence. Checks that need taste or real external data are marked "needs you"
for the user. A check that keeps finding bugs should become an automated test. `make seed-fixtures` fills a DB
offline from `tests/fixtures/feeds` (`paused` feeds with `fixture://` URLs, ingested through the real service) so QA
has realistic data without network.

## Gate
`make check` (lint + typecheck + tests) must pass before merge, locally and in CI. CI (`.github/workflows/check.yml`) runs it on every PR and push to
`main`, with `UV_LOCKED=1` (a stale `uv.lock` fails), then fails if `make gen-api` changes `schema.d.ts`.
