---
id: T-005
title: Backend scaffold
milestone: M1
status: done
blocked_by: [T-002, T-004]
---

## Scope
- `backend/` package via uv; FastAPI app with health endpoint
- Layer folders per T-004 (api/, services/, repos/, models/)
- ruff, pyright, pytest configured; one passing test per layer pattern
- Settings via pydantic-settings + `.env.example`
- Make/just targets or scripts: `dev`, `test`, `lint`

## Acceptance
- [x] `test` and `lint` pass from a clean clone
- [x] README dev instructions

## Implementation notes (2026-12-12)
- Python 3.14, `src/` layout at `backend/src/blog_aggregator`, layer folders per architecture doc.
- The health endpoint runs through all layers (router → `HealthService` → `HealthRepo` → `SELECT 1`) to serve
  as the reference pattern. `tests/test_health.py` has one test per layer showing how each is tested.
- `create_app(settings)` factory. Engine and session factory live on `app.state`. Session per request via
  `api/deps.py`.
- SQLite pragmas (WAL, foreign_keys, busy_timeout) are applied on connect. A test asserts them.
- Alembic: the DB URL comes from settings (`-x db_url=` override), `render_as_batch=True` for SQLite,
  constraint naming convention on `Base.metadata`. No migrations yet; T-008 adds the first. A test upgrades a
  temp DB to head.
- Root `Makefile`: `install`, `dev`, `test`, `lint`, `format`, `typecheck`, `check`, `migrate`.
- Verified: `make check` passes (8 tests after review fixes); `make dev` serves `GET /api/health` → `{"ok":true,"database":true}`.
- Verified (from T-002): this Python's sqlite3 supports `enable_load_extension`, so sqlite-vec stays an option.

## PR #1 review (multi-review, 2026-12-14)
- Fixed: datetimes came back naive from SQLite, so added a `UTCDateTime` type with a round-trip test;
  busy_timeout now asserted; health returns 503 when unhealthy; removed unused `log_level` (returns with
  logging in T-009) and the `uv init` stub; Alembic `fileConfig` no longer disables existing loggers.
- Dropped: "missing `alembic/versions/` breaks a clean clone". Verified false: Alembic creates the folder.

## Workflow added in this PR
- `/multi-review` and `/merge-check` skills; a PreToolUse hook blocks PR merges unless the head sha passed
  merge-check (see tracker decision log). Documenting them in CLAUDE.md is carried in T-007.

## Lessons / follow-ups
- Starlette's TestClient warns that `httpx` is deprecated and asks for `httpx2`. Using `httpx2` as the test
  dependency. **Follow-up for T-009:** re-evaluate httpx vs httpx2 for the feed client (T-002 assumed httpx).
