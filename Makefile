.PHONY: install dev test lint format typecheck check migrate

BACKEND := cd backend &&

install:  ## Install backend dependencies
	$(BACKEND) uv sync

dev:  ## Run the backend with auto-reload (single worker: the scheduler must not run twice)
	$(BACKEND) uv run uvicorn blog_aggregator.main:create_app --factory --reload --port 8000

test:  ## Run backend tests
	$(BACKEND) uv run pytest

lint:  ## Lint + format check
	$(BACKEND) uv run ruff check . && uv run ruff format --check .

format:  ## Auto-format and apply safe lint fixes
	$(BACKEND) uv run ruff format . && uv run ruff check --fix .

typecheck:
	$(BACKEND) uv run pyright

check: lint typecheck test  ## Everything CI would run

migrate:  ## Apply DB migrations
	$(BACKEND) uv run alembic upgrade head
