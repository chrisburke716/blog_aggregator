from pathlib import Path

from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext

from alembic import command
from blog_aggregator.db import create_db_engine
from blog_aggregator.models import Base

BACKEND_DIR = Path(__file__).resolve().parents[2]


def _upgrade_to_head(db_url: str) -> None:
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url={db_url}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "head")


def test_migrations_upgrade_to_head(tmp_path: Path) -> None:
    _upgrade_to_head(f"sqlite:///{tmp_path / 'm.db'}")


def test_models_match_migrations(tmp_path: Path) -> None:
    """Fails when a model changed without a migration: run `alembic revision --autogenerate`."""
    db_url = f"sqlite:///{tmp_path / 'm.db'}"
    _upgrade_to_head(db_url)
    engine = create_db_engine(db_url)
    with engine.connect() as conn:
        diffs = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    engine.dispose()
    assert diffs == []
