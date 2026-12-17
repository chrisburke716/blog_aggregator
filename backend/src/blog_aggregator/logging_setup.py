import logging
import sys
from logging.handlers import RotatingFileHandler
from pathlib import Path

_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"
_handlers: list[logging.Handler] = []


def configure_logging(level: str, log_dir: Path) -> None:
    """Log to stdout and a rotating ``log_dir/app.log``. Calling again replaces its own handlers."""
    root = logging.getLogger()
    # Only our handlers are swapped: basicConfig(force=True) would also drop pytest's and uvicorn's.
    for handler in _handlers:
        root.removeHandler(handler)
        handler.close()
    log_dir.mkdir(parents=True, exist_ok=True)
    _handlers[:] = [
        logging.StreamHandler(sys.stdout),
        RotatingFileHandler(log_dir / "app.log", maxBytes=5_000_000, backupCount=3),
    ]
    formatter = logging.Formatter(_FORMAT)
    for handler in _handlers:
        handler.setFormatter(formatter)
        root.addHandler(handler)
    root.setLevel(level.upper())
