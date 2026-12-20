from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ directory; the repo root is its parent.
BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_prefix="BLOG_AGG_",
        extra="ignore",
    )

    database_url: str = f"sqlite:///{REPO_ROOT / 'data' / 'app.db'}"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    log_dir: Path = REPO_ROOT / "data" / "logs"
    poll_feeds: bool = True
    poll_interval_minutes: int = Field(default=60, gt=0)
    openai_api_key: SecretStr | None = None
    decision_model: str = "gpt-6-luna"


@lru_cache
def get_settings() -> Settings:
    return Settings()
