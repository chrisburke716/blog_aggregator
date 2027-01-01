# Blog Aggregator

A personal app for reading blog articles in one place and finding new high-quality ones, with LLM-based ranking.

- Planning and tickets: [`planning/TRACKER.md`](planning/TRACKER.md)
- Architecture: [`docs/architecture.md`](docs/architecture.md)
- Testing: [`docs/testing.md`](docs/testing.md)

## Development

Requires [uv](https://docs.astral.sh/uv/) (it provides Python 3.14) and Node 20.19+ with npm.

```sh
make install     # install backend and frontend dependencies
make migrate     # create/upgrade the SQLite DB (data/app.db)
make seed        # add the murat feed; make dev ingests it on startup (more: POST /api/feeds, see /docs)
make score       # score articles on topic relevance (needs BLOG_AGG_OPENAI_API_KEY; asks first)
make dev         # API at http://localhost:8000 (docs at /docs)
make dev-fe      # frontend at http://localhost:5173 (run alongside make dev)
make worktree-init  # in a new git worktree: link backend/.env, install deps, snapshot the main checkout's DB
make gen-api     # regenerate frontend API types after changing backend schemas
make tickets     # open tickets: in progress (any worktree), ready, blocked
make check       # lint + typecheck + tests, backend and frontend
```

In a git worktree, `make dev` / `make dev-fe` use that worktree's own ports (`scripts/ports.sh`) and print them.

Claude's `/qa` skill drives a headless browser: install it once with `cd frontend && npx playwright install chromium`.

Settings come from env vars or `backend/.env` (see `backend/.env.example`). All use the `BLOG_AGG_` prefix.
