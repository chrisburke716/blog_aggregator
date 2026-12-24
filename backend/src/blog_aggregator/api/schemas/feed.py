from datetime import datetime
from typing import Any

from pydantic import AliasPath, BaseModel, ConfigDict, Field, HttpUrl

from blog_aggregator.models import FeedStatus
from blog_aggregator.services.feed import ImportStatus
from blog_aggregator.services.ingestion import RefreshStatus


class ErrorDetail(BaseModel):
    # A string from our HTTPException, a list from FastAPI request validation (both can be 422).
    detail: str | list[dict[str, Any]]


class FeedCreate(BaseModel):
    url: HttpUrl = Field(description="A feed URL, or a page that links its feed")


class FeedResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    feed_url: str
    site_url: str | None
    title: str | None
    status: FeedStatus
    last_fetched_at: datetime | None
    last_fetch_status: str | None
    last_fetch_error: str | None


class CandidateFeedResponse(FeedResponse):
    articles: int
    saved: int = Field(description="Its articles I saved")
    cited_by: int = Field(description="Feeds I follow with an article linking to one of its")


class OpmlImport(BaseModel):
    opml: str = Field(max_length=1_000_000, description="The text of an OPML subscription export")


class ImportResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    url: str = Field(description="The feed URL as written in the file")
    status: ImportStatus
    feed: FeedResponse | None
    error: str | None


class RefreshResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    feed_id: int
    feed_title: str | None = Field(validation_alias=AliasPath("feed", "title"), default=None)
    status: RefreshStatus
    new: int
    updated: int
    error: str | None


class BackfillResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    feed_id: int
    new: int
    updated: int
