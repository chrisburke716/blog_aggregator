from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column

from blog_aggregator.models.base import Base, TimestampMixin, UTCDateTime, str_enum


class FeedStatus(StrEnum):
    ACTIVE = "active"
    PAUSED = "paused"
    CANDIDATE = "candidate"
    REMOVED = "removed"  # soft delete: not polled, articles kept; feeds are never hard-deleted


class Feed(TimestampMixin, Base):
    __tablename__ = "feed"

    id: Mapped[int] = mapped_column(primary_key=True)
    feed_url: Mapped[str] = mapped_column(unique=True)
    site_url: Mapped[str | None]
    title: Mapped[str | None]
    description: Mapped[str | None]
    adapter: Mapped[str] = mapped_column(default="generic")
    status: Mapped[FeedStatus] = mapped_column(str_enum(FeedStatus), default=FeedStatus.ACTIVE)
    etag: Mapped[str | None]
    last_modified: Mapped[str | None]
    last_fetched_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    last_fetch_status: Mapped[str | None]
    last_fetch_error: Mapped[str | None]
    backfill_state: Mapped[dict[str, Any]] = mapped_column(
        MutableDict.as_mutable(JSON), default=dict
    )
    extra: Mapped[dict[str, Any]] = mapped_column(MutableDict.as_mutable(JSON), default=dict)
