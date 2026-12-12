from pathlib import Path

from alembic.config import Config

from alembic import command

BACKEND_DIR = Path(__file__).resolve().parents[1]


def test_migrations_upgrade_to_head(tmp_path: Path) -> None:
    cfg = Config(BACKEND_DIR / "alembic.ini")
    cfg.cmd_opts = type("Opts", (), {"x": [f"db_url=sqlite:///{tmp_path / 'm.db'}"]})()  # type: ignore[assignment]
    command.upgrade(cfg, "head")
