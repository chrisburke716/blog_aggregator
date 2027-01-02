from datetime import datetime

from pydantic import AliasPath, BaseModel, ConfigDict, Field

from blog_aggregator.api.schemas.label import ArticleLabel
from blog_aggregator.models import ContentStatus, FeedStatus, Triage


class TopicScore(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    topic: str
    name: str
    score: float
    model: str | None
    scored_at: datetime


class DocumentSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    feed_id: int | None
    feed_title: str | None = Field(validation_alias=AliasPath("feed", "title"), default=None)
    feed_status: FeedStatus | None = Field(
        validation_alias=AliasPath("feed", "status"), default=None
    )
    title: str | None
    url: str
    author: str | None
    published_at: datetime | None
    excerpt: str | None
    word_count: int | None
    content_status: ContentStatus
    priority: float | None
    triage: Triage
    triaged_at: datetime | None
    done_at: datetime | None


class DocumentDetail(DocumentSummary):
    content_html: str | None
    # filled by the router; required in the response schema
    scores: list[TopicScore] = []
    labels: list[ArticleLabel] = Field(default=[], description="My own topic ratings")
    links: list[DocumentSummary] = Field(default=[], description="Articles this one links to")
    linked_from: list[DocumentSummary] = Field(default=[], description="Articles linking to it")


class DocumentListItem(DocumentSummary):
    top_topic: TopicScore | None = None  # filled by the router


class DocumentPage(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    items: list[DocumentListItem]
    total: int


class NoteLink(BaseModel):
    obsidian_url: str
