# Blog Aggregator

A personal app for reading blog articles in one place and finding new high-quality ones, with LLM-based ranking.

- Planning and tickets: [`planning/TRACKER.md`](planning/TRACKER.md)
- Architecture: [`docs/architecture.md`](docs/architecture.md)
- Testing: [`docs/testing.md`](docs/testing.md)

## Development

Requires [uv](https://docs.astral.sh/uv/). uv provides Python 3.14 if you don't have it.

```sh
make install     # install backend dependencies
make migrate     # create/upgrade the SQLite DB (data/app.db)
make dev         # API at http://localhost:8000 (docs at /docs)
make check       # lint + typecheck + tests
```

Settings come from env vars or `backend/.env` (see `backend/.env.example`). All use the `BLOG_AGG_` prefix.
