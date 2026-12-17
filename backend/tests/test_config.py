import pytest
from pydantic import ValidationError

from blog_aggregator.config import Settings


def test_unknown_log_level_is_rejected_at_settings_load() -> None:
    with pytest.raises(ValidationError):
        Settings(log_level="LOUD")  # type: ignore[arg-type]
