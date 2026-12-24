from enum import StrEnum

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from blog_aggregator.models.base import Base, TimestampMixin, str_enum


class LinkStatus(StrEnum):
    PENDING = "pending"  # not resolved yet: the link pass's queue
    ARTICLE = "article"
    NO_FEED = "no_feed"
    NOT_ARTICLE = "not_article"
    SKIPPED = "skipped"
    FAILED = "failed"


class DocumentLink(TimestampMixin, Base):
    """A link in a followed-feed article; `target_document_id` is set when it is an article."""

    __tablename__ = "document_link"
    __table_args__ = (UniqueConstraint("from_document_id", "url"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    from_document_id: Mapped[int] = mapped_column(ForeignKey("document.id", ondelete="CASCADE"))
    url: Mapped[str] = mapped_column(index=True)  # normalized
    status: Mapped[LinkStatus] = mapped_column(str_enum(LinkStatus))
    target_document_id: Mapped[int | None] = mapped_column(
        ForeignKey("document.id", ondelete="SET NULL"), index=True
    )
