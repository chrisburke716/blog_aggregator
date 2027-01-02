.PHONY: install worktree-init tickets dev dev-fe test lint format typecheck check migrate seed seed-fixtures score gen-api

BACKEND := cd backend &&
FRONTEND := cd frontend &&
# Assign first: `eval "$(cmd)"` alone exits 0 even when cmd fails.
PORTS := p="$$(scripts/ports.sh)" && eval "$$p" &&

install:  ## Install backend and frontend dependencies
	$(BACKEND) uv sync
	$(FRONTEND) npm ci

worktree-init:  ## Set up a new worktree: link main's backend/.env, install deps, snapshot main's DB, migrate
	scripts/worktree-init.sh

tickets:  ## List open tickets: in progress (any worktree), ready, blocked
	@python3 scripts/tickets.py

# A worktree's article IDs differ from main's, so it doesn't write to the notes folder in backend/.env.
dev:  ## Run the backend with auto-reload on :8000 or this worktree's port (single worker: the scheduler must not run twice)
	$(PORTS) if [ "$$API_PORT" != 8000 ]; then \
	  export BLOG_AGG_NOTES_DIR="$${BLOG_AGG_NOTES_DIR:-$(CURDIR)/data/notes}"; mkdir -p "$(CURDIR)/data/notes"; fi && \
	$(BACKEND) uv run uvicorn blog_aggregator.main:create_app --factory --reload --port $$API_PORT

# --strictPort: fail on a busy port instead of sliding onto another worktree's.
dev-fe:  ## Run the frontend dev server on :5173 or this worktree's port (proxies /api to make dev's port)
	$(PORTS) $(FRONTEND) BLOG_AGG_API_URL=http://localhost:$$API_PORT npm run dev -- --port $$FE_PORT --strictPort

test:  ## Run backend and frontend tests
	$(BACKEND) uv run pytest
	$(FRONTEND) npm test

lint:  ## Lint + format check
	$(BACKEND) uv run ruff check . && uv run ruff format --check .
	$(FRONTEND) npm run lint

format:  ## Auto-format and apply safe lint fixes
	$(BACKEND) uv run ruff format . && uv run ruff check --fix .
	$(FRONTEND) npm run format

typecheck:
	$(BACKEND) uv run pyright
	$(FRONTEND) npm run typecheck

check: lint typecheck test  ## Everything CI would run

migrate:  ## Apply DB migrations
	$(BACKEND) uv run alembic upgrade head

seed:  ## Add the murat feed to data/app.db (ingested on the next startup or refresh)
	$(BACKEND) uv run python -m blog_aggregator.seed

seed-fixtures:  ## Ingest backend/tests/fixtures/feeds into the DB offline (for /qa)
	$(BACKEND) uv run python -m blog_aggregator.seed --fixtures

score:  ## Score articles on topic relevance; asks first. ARGS="--help" for options
	$(BACKEND) uv run python -m blog_aggregator.score $(ARGS)

gen-api:  ## Regenerate the frontend's API types from the backend's OpenAPI schema
	$(FRONTEND) npm run gen:api
