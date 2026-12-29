from datetime import datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import JSON, ForeignKey, Index, UniqueConstraint
from sqlalchemy.ext.mutable import MutableDict
from sqlalchemy.orm import Mapped, mapped_column, relationship

from blog_aggregator.models.base import Base, TimestampMixin, UTCDateTime, str_enum
from blog_aggregator.models.feed import Feed


class DocumentSource(StrEnum):
    FEED = "feed"
    LINK = "link"
    SITEMAP = "sitemap"
    ARCHIVE = "archive"
    WEB = "web"
    MANUAL = "manual"


class ContentStatus(StrEnum):
    FULL = "full"
    STUB = "stub"
    EXTRACTED = "extracted"
    FAILED = "failed"


class Triage(StrEnum):
    NEW = "new"
    SAVED = "saved"
    DISMISSED = "dismissed"


class Document(TimestampMixin, Base):
    __tablename__ = "document"
    __table_args__ = (
        UniqueConstraint("feed_id", "dedupe_key"),
        Index("ix_document_feed_id_published_at", "feed_id", "published_at"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    feed_id: Mapped[int | None] = mapped_column(ForeignKey("feed.id", ondelete="RESTRICT"))
    source: Mapped[DocumentSource] = mapped_column(str_enum(DocumentSource))
    dedupe_key: Mapped[str]
    guid: Mapped[str | None]
    url: Mapped[str] = mapped_column(index=True)  # not unique: site-URL stubs share one
    title: Mapped[str | None]
    author: Mapped[str | None]
    published_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    source_updated_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    excerpt: Mapped[str | None]
    content_raw_html: Mapped[str | None] = mapped_column(deferred=True)
    content_html: Mapped[str | None] = mapped_column(deferred=True)
    content_text: Mapped[str | None] = mapped_column(deferred=True)
    content_status: Mapped[ContentStatus] = mapped_column(str_enum(ContentStatus))
    word_count: Mapped[int | None]
    extra: Mapped[dict[str, Any]] = mapped_column(MutableDict.as_mutable(JSON), default=dict)
    fetched_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    priority: Mapped[float | None] = mapped_column(index=True)  # max of current topic relevance
    # Article state: only DocumentService's moves write these; ingestion must leave them alone.
    triage: Mapped[Triage] = mapped_column(
        str_enum(Triage), default=Triage.NEW, server_default=Triage.NEW.value
    )
    triaged_at: Mapped[datetime | None] = mapped_column(UTCDateTime)  # null iff triage is new
    done_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    opened_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    links_extracted_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    feed: Mapped[Feed | None] = relationship()
