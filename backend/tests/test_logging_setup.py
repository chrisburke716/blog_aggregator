import logging
from collections.abc import Iterator
from pathlib import Path

import pytest

from blog_aggregator.logging_setup import configure_logging


@pytest.fixture(autouse=True)
def restore_root_logger() -> Iterator[None]:
    root = logging.getLogger()
    handlers, level = root.handlers[:], root.level
    yield
    for handler in root.handlers:
        if handler not in handlers:
            handler.close()
    root.handlers[:] = handlers
    root.setLevel(level)


def _log_text(log_dir: Path) -> str:
    for handler in logging.getLogger().handlers:
        handler.flush()
    return (log_dir / "app.log").read_text()


def test_writes_records_to_app_log_in_log_dir(tmp_path: Path) -> None:
    configure_logging("INFO", tmp_path)
    logging.getLogger("blog_aggregator.test").info("hello file")
    assert "hello file" in _log_text(tmp_path)


def test_level_filters_lower_records(tmp_path: Path) -> None:
    configure_logging("WARNING", tmp_path)
    logging.getLogger("blog_aggregator.test").info("quiet")
    logging.getLogger("blog_aggregator.test").warning("loud")
    text = _log_text(tmp_path)
    assert "loud" in text
    assert "quiet" not in text


def test_configuring_twice_does_not_duplicate_records(tmp_path: Path) -> None:
    configure_logging("INFO", tmp_path)
    configure_logging("INFO", tmp_path)
    logging.getLogger("blog_aggregator.test").info("once")
    assert _log_text(tmp_path).count("once") == 1
