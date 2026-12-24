"""ORM models. Import every model module here so Alembic autogenerate sees them."""

from blog_aggregator.models.base import Base, TimestampMixin
from blog_aggregator.models.document import ContentStatus, Document, DocumentSource, Triage
from blog_aggregator.models.feed import Feed, FeedStatus
from blog_aggregator.models.link import DocumentLink, LinkStatus
from blog_aggregator.models.rating import Prompt, Rater, Rating

__all__ = [
    "Base",
    "ContentStatus",
    "Document",
    "DocumentLink",
    "DocumentSource",
    "Feed",
    "FeedStatus",
    "LinkStatus",
    "Prompt",
    "Rater",
    "Rating",
    "TimestampMixin",
    "Triage",
]
