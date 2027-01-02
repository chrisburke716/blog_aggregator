from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, Index, text
from sqlalchemy.orm import Mapped, mapped_column

from blog_aggregator.models.base import Base, UTCDateTime, str_enum, utcnow


class Rater(StrEnum):
    LLM = "llm"
    USER = "user"


class Prompt(Base):
    """A prompt version a rating was made with, kept so old scores stay explainable."""

    __tablename__ = "prompt"

    hash: Mapped[str] = mapped_column(primary_key=True)
    name: Mapped[str]
    template: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Rating(Base):
    # LLM rows aren't unique per (document, dimension): history is kept, a re-score adds a row;
    # latest = max id. My own ratings keep none: one row, updated in place.
    __tablename__ = "rating"
    __table_args__ = (
        Index("ix_rating_document_dimension", "document_id", "dimension", "id"),
        Index(
            "uq_rating_user_document_dimension",
            "document_id",
            "dimension",
            unique=True,
            sqlite_where=text("rater = 'user'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("document.id", ondelete="CASCADE"))
    dimension: Mapped[str]  # e.g. "relevance:llm_evals"
    score: Mapped[float]
    scale: Mapped[str]  # "prob": 0-1 probability; "binary": my label, 1 applies, 0 wrong topic
    rationale: Mapped[str | None]
    label: Mapped[str | None]  # display name, on my labels only
    rater: Mapped[Rater] = mapped_column(str_enum(Rater))
    model: Mapped[str | None]
    prompt_hash: Mapped[str | None] = mapped_column(ForeignKey("prompt.hash"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
