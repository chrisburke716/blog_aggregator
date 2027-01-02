from pathlib import Path

import pytest
from pydantic import ValidationError

from blog_aggregator.config import Settings


def test_unknown_log_level_is_rejected_at_settings_load() -> None:
    with pytest.raises(ValidationError):
        Settings(log_level="LOUD")  # type: ignore[arg-type]


def test_an_empty_notes_dir_is_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BLOG_AGG_NOTES_DIR", "")
    assert Settings().notes_dir is None


def test_notes_dir_expands_the_home_folder(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BLOG_AGG_NOTES_DIR", "~/vault/blog notes")
    assert Settings().notes_dir == Path.home() / "vault" / "blog notes"


def test_a_relative_notes_dir_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BLOG_AGG_NOTES_DIR", "vault/notes")
    with pytest.raises(ValidationError, match="absolute path"):
        Settings()
