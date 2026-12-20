.PHONY: install dev dev-fe test lint format typecheck check migrate seed seed-fixtures score gen-api

BACKEND := cd backend &&
FRONTEND := cd frontend &&

install:  ## Install backend and frontend dependencies
	$(BACKEND) uv sync
	$(FRONTEND) npm ci

dev:  ## Run the backend with auto-reload (single worker: the scheduler must not run twice)
	$(BACKEND) uv run uvicorn blog_aggregator.main:create_app --factory --reload --port 8000

dev-fe:  ## Run the frontend dev server on :5173 (proxies /api to :8000)
	$(FRONTEND) npm run dev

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
