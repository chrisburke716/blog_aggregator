from pydantic import AliasPath, BaseModel, ConfigDict, Field

from blog_aggregator.services.ingestion import RefreshStatus


class RefreshResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    feed_id: int
    feed_title: str | None = Field(validation_alias=AliasPath("feed", "title"), default=None)
    status: RefreshStatus
    new: int
    updated: int
    error: str | None
