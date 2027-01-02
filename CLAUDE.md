# Blog Aggregator

A personal app for reading blog articles in one place and finding good new ones, ranked by an LLM.
Single user, runs locally.

## Read first
- `planning/TRACKER.md`: milestones, tickets, open questions (`Q-` product, `D-` technical), decision log.
- The ticket you're working on: `planning/tickets/T-NNN-*.md`.
- `docs/architecture.md` (layers, data model, conventions) and `docs/testing.md`.

## Stack
- Backend: Python 3.14, uv, FastAPI, SQLAlchemy 2 + Alembic, SQLite, pydantic-settings. ruff, pyright, pytest.
- Frontend: Vite + React + TypeScript, MUI, TanStack Query + Router, Vitest + RTL + MSW.
  **Before writing or changing anything in `frontend/`, load the `frontend` skill.**

## Commands (from repo root)
```sh
make install   # backend + frontend deps
make migrate   # create/upgrade data/app.db
make seed      # add the murat feed (make seed-fixtures: fixture feeds offline, for /qa)
make dev       # API on :8000 (single worker: the scheduler must not run twice)
make dev-fe    # frontend on :5173, proxies /api to make dev's port
make worktree-init  # new worktree: link backend/.env, install deps, snapshot main's data/app.db, migrate
make tickets   # open tickets: in progress (any worktree), ready, blocked
make gen-api   # regenerate frontend/src/api/schema.d.ts after changing API schemas; commit it (CI fails if stale)
make check     # lint + typecheck + tests (backend + frontend); must pass before merge; CI runs it on every PR
make format    # ruff + prettier/eslint fixes
```
Run one test: `cd backend && uv run pytest tests/test_health.py -k name`.

## Parallel work
- One worktree per ticket session: new T3 threads default to a worktree (a T3 project setting), with the branch named `t-NNN-short-name` (or renamed at `/plan-ticket`). Never switch branches in the main checkout.
- T3 runs `make worktree-init` on worktree creation. The worktree gets its own copy of main's DB, so a branch's
  migrations never touch main's. To refresh the copy, delete `data/app.db*` and run it again.
- A worktree's `make dev` writes article notes to its own `data/notes`, not the vault folder in `backend/.env`
  (`make dev BLOG_AGG_NOTES_DIR=...` overrides it).
- Ports come from `scripts/ports.sh`: :8000/:5173 in the main checkout, and the next free offset in each
  worktree (`make dev` / `make dev-fe` print their URLs). Run a ticket's walkthrough from its worktree, at those
  URLs.

## Backend conventions
Full detail in `docs/architecture.md`. The rules people break most:
- Layers: `api/` → `services/` → `repos/` / `clients/`. Imports never point upward.
- Routers call services only, never repos or the session. Services own `commit`. Repos never commit.
  Clients and ingestion adapters never touch the DB.
- Sync everywhere: `def` endpoints, sync SQLAlchemy. Parallel work uses a thread pool, not async.
- Repos and services return ORM objects. API schemas are separate Pydantic models with `from_attributes`.
- Every datetime column is `UTCDateTime`; use `utcnow()`, never naive datetimes.
- Schema changes go through an Alembic migration (autogenerate, then read and fix by hand).
- Settings live in `config.py` with the `BLOG_AGG_` prefix; keep `backend/.env.example` in step.
- `/api/health` is the reference slice: copy its shape (router → service → repo, and one test per layer in
  `tests/test_health.py`) for new features.

## Code comments
Backend and frontend. Agents over-comment by default; keep comments few and load-bearing.
- Comment only what the code can't show: a non-obvious *why*, an outside constraint (a SQLite or library quirk,
  a real feed's behavior), or a deliberate choice an agent might otherwise "fix" (`# not unique: ...`).
- No comments that restate the code, narrate steps, or record history ("added for T-008", "changed from X").
  History belongs in commits and tickets.
- Docstrings only where the name and types don't make the contract clear, not on every function.
- A known limit gets `# shortcut: <limit>, <when to upgrade>`. No commented-out code.

## Testing
See `docs/testing.md`. In short: real temp SQLite (never mock the DB), no network (fixtures and fake clients),
test behavior through public methods, every bug fix adds a test. LLM evals are separate and never run in
`make check`.

## Workflow
`/orchestrate T-NNN` runs these steps from wherever the ticket is, stopping at the plan, QA and merge gates
(`/orchestrate status T-NNN` only reports). Each step can still be run by hand.
1. One branch and one PR per ticket: `t-NNN-short-name`. Set the ticket to `in-progress`.
2. Plan and refine (`/plan-ticket`), before writing code: add a `## Plan` section to the ticket (the build
   steps, files and tests) and an `### Open points` list of anything that needs the user: ambiguous
   user-facing behavior, and anything that changes or makes an exception to an earlier decision or an
   architecture rule. Each point gets a recommendation. Settle them with the user, record each answer in the
   plan (and in the decision log if it is a decision), and wait for the user's go-ahead before building.
3. Build it test-first (`docs/testing.md` "Tests first"): per plan step, write the tests, see them fail for
   the right reason, then make them pass. Log the red run and any deviations from the plan in the ticket's
   `## Build log`. Keep `make check` green between steps.
4. Open the PR (use the `pr-description` skill for the body).
5. `/multi-review`, then fix what's worth fixing. Record what was fixed and what was dropped in the ticket,
   and add a "Lessons" section: what you'd do differently, what the workflow should change.
6. Manual QA: write a `## Manual QA` section in the ticket with two checklists of `1. [ ]` boxes, each step with its
   expected result, to try in the running app (`make dev` + `make dev-fe`) or against the API (`curl`, `/docs`):
   - `### Walkthrough` (for the user): 3-6 happy-path steps that show what was built, in the order a user
     would meet it. The user runs these to understand the change; `/qa` doesn't tick them.
   - `### /qa checks`: everything else: error and empty states, edge cases, and what tests can't see
     (layout, colors, console, real data).
   Then run `/qa`: it runs the `/qa checks` on an isolated stack (headless browser + `curl`) and annotates each
   as pass, fail or needs-you. The user runs the walkthrough and any needs-you checks; a failed check is a bug
   to fix before merge. Skip only for changes with nothing to run (docs, planning), and say so in the section.
   After `/qa` passes, and before the user's walkthrough, make an explainer with the `explain-diff-html` skill
   (PR diff against `main`), saved as `~/explainers/YYYY-MM-DD-<ticket>-<slug>.html`, and record it in the ticket
   as `Explainer: <path> at <short sha>` at the end of `## Manual QA`. Remake it if code changes after that sha.
7. `/merge-check`: brings the ticket, tracker, docs and PR description up to date and records a pass.
   A PreToolUse hook blocks merges of any PR head that hasn't passed it.
8. The user decides when to merge.

Planning-only work (every changed file under `planning/`: new tickets, tracker edits) skips steps 2-6 and the
user's merge: commit on a `planning-<slug>` branch (a worktree, not the main checkout), open a PR, run
`/merge-check`, then turn on auto-merge (`pull_request_merge` with `auto: true`, method `merge`). GitHub merges it
once CI passes. Nothing pushes to `main` directly: the ruleset requires PRs and the hook blocks the push.
Feature work keeps the full workflow and the user's merge.

## Keeping the tracker honest
- Ticket status lives in the ticket's front matter and in its `TRACKER.md` row. Keep both in step.
- A decision made while working (a library swap, a new convention, a design change) gets a dated row in the
  decision log, plus a line in the doc where it belongs.
- Anything deferred goes into the ticket that will do it (a "Carried over" section) or a new ticket, never
  only into a PR comment.
- An answered `Q-`/`D-` question: update its lean or mark it resolved, and log the decision.
