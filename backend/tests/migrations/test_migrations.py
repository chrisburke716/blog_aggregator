from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from sqlalchemy import text

from alembic import command
from blog_aggregator.db import create_db_engine
from blog_aggregator.models import Base

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _upgrade_to_head(db_url: str) -> None:
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "head")


def test_models_match_migrations(tmp_path: Path) -> None:
    """Upgrades an empty DB to head, then fails if a model changed without a migration.

    Fix: `uv run alembic revision --autogenerate -m "..."`, then read it.
    """
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    _upgrade_to_head(db_url)
    engine = create_db_engine(db_url)
    with engine.connect() as conn:
        diffs = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diffs == []


def test_t017_migration_clears_cached_headers_so_feeds_refetch(tmp_path: Path) -> None:
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "9ff9e03b132e")
    engine = create_db_engine(db_url)
    with engine.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO feed (feed_url, adapter, status, etag, last_modified, backfill_state,"
                " extra, created_at, updated_at) VALUES ('https://a.example.com/feed', 'generic',"
                " 'active', '\"v1\"', 'Thu, 17 Dec 2026', '{}', '{}', '2026-12-17', '2026-12-17')"
            )
        )
    command.upgrade(cfg, "head")
    with engine.connect() as conn:
        assert conn.execute(text("SELECT etag, last_modified FROM feed")).one() == (None, None)
    engine.dispose()
