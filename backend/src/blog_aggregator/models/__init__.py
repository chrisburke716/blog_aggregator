"""ORM models. Import every model module here so Alembic autogenerate sees them."""

from blog_aggregator.models.base import Base, TimestampMixin

__all__ = ["Base", "TimestampMixin"]
