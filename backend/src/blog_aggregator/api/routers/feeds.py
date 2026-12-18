from fastapi import APIRouter, HTTPException, Response, status

from blog_aggregator.api.deps import IngestionServiceDep
from blog_aggregator.api.schemas.feed import RefreshResponse
from blog_aggregator.services.ingestion import (
    FeedNotFoundError,
    FeedRemovedError,
    RefreshStatus,
)

router = APIRouter(tags=["feeds"])


@router.post("/feeds/refresh", response_model=list[RefreshResponse])
def refresh_all_feeds(service: IngestionServiceDep) -> list[RefreshResponse]:
    """Refreshes every active feed. Always 200: a feed's failure is in its item's `status`."""
    return [RefreshResponse.model_validate(r) for r in service.refresh_all()]


@router.post(
    "/feeds/{feed_id}/refresh",
    response_model=RefreshResponse,
    responses={
        404: {"description": "No such feed"},
        409: {"description": "Feed was removed"},
        502: {"model": RefreshResponse, "description": "Fetching or parsing the feed failed"},
    },
)
def refresh_feed(feed_id: int, service: IngestionServiceDep, response: Response) -> RefreshResponse:
    try:
        result = service.refresh_by_id(feed_id)
    except FeedNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feed not found") from None
    except FeedRemovedError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Feed was removed") from None
    if result.status is RefreshStatus.ERROR:
        response.status_code = status.HTTP_502_BAD_GATEWAY
    return RefreshResponse.model_validate(result)
