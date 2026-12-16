from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy import Engine, Integer
from sqlalchemy.exc import StatementError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from blog_aggregator.models import TimestampMixin
from blog_aggregator.models.base import UTCDateTime


# Own base so this test table never joins the app's metadata (which Alembic compares against).
class _TestBase(DeclarativeBase):
    pass


class _Row(TimestampMixin, _TestBase):
    __tablename__ = "_test_row"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    seen_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)


@pytest.fixture
def db(engine: Engine) -> Session:
    _TestBase.metadata.create_all(engine)
    return Session(engine)


def test_datetimes_round_trip_as_utc_aware(db: Session) -> None:
    plus_two = datetime(2026, 1, 1, 12, tzinfo=timezone(timedelta(hours=2)))
    db.add(_Row(id=1, seen_at=plus_two))
    db.commit()
    db.expunge_all()

    row = db.get(_Row, 1)
    assert row is not None
    assert row.created_at.tzinfo is UTC
    assert row.seen_at == datetime(2026, 1, 1, 10, tzinfo=UTC)


def test_naive_datetime_rejected(db: Session) -> None:
    db.add(_Row(id=2, seen_at=datetime(2026, 1, 1)))
    with pytest.raises(StatementError):
        db.commit()
