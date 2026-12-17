from pydantic import BaseModel, ConfigDict

from blog_aggregator.services.ingestion import RefreshStatus


class RefreshResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    feed_id: int
    status: RefreshStatus
    new: int
    updated: int
    error: str | None
