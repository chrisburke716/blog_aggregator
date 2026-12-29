from fastapi import APIRouter, HTTPException, Response, status

from blog_aggregator.api.deps import FeedServiceDep, IngestionServiceDep
from blog_aggregator.api.schemas.feed import (
    BackfillResponse,
    CandidateFeedResponse,
    ErrorDetail,
    FeedCreate,
    FeedGraphEdge,
    FeedGraphNode,
    FeedGraphResponse,
    FeedResponse,
    ImportResult,
    OpmlImport,
    RefreshResponse,
)
from blog_aggregator.services.feed import (
    AddOutcome,
    FeedUnreachableError,
    NoFeedFoundError,
    OpmlParseError,
)
from blog_aggregator.services.ingestion import (
    BackfillFailedError,
    BackfillUnsupportedError,
    FeedNotFoundError,
    FeedRemovedError,
    RefreshStatus,
)

router = APIRouter(tags=["feeds"])


@router.get("/feeds", response_model=list[FeedResponse])
def list_feeds(service: FeedServiceDep) -> list[FeedResponse]:
    """The feeds I follow: removed feeds and candidates are left out."""
    return [FeedResponse.model_validate(f) for f in service.list_followed()]


@router.get("/feeds/candidates", response_model=list[CandidateFeedResponse])
def list_candidate_feeds(service: FeedServiceDep) -> list[CandidateFeedResponse]:
    """Feeds of linked articles, not followed: most saved first, then most cited."""
    return [
        CandidateFeedResponse(
            **FeedResponse.model_validate(c.feed).model_dump(),
            articles=c.articles,
            saved=c.saved,
            cited_by=c.cited_by,
        )
        for c in service.list_candidates()
    ]


# before /feeds/{feed_id}, or "graph" is read as an id
@router.get("/feeds/graph", response_model=FeedGraphResponse)
def feed_graph(service: FeedServiceDep) -> FeedGraphResponse:
    """Which feeds link to which: feeds on an edge; self-links and removed feeds left out."""
    graph = service.graph()
    return FeedGraphResponse(
        nodes=[FeedGraphNode.model_validate(n) for n in graph.nodes],
        edges=[FeedGraphEdge(source=s, target=t, articles=n) for s, t, n in graph.edges],
    )


@router.post(
    "/feeds",
    response_model=FeedResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {
            "model": FeedResponse,
            "description": "Already a feed; now active again if it wasn't",
        },
        422: {"model": ErrorDetail, "description": "Not an http(s) URL, or no feed found there"},
        502: {"model": ErrorDetail, "description": "Fetching the URL failed"},
    },
)
def add_feed(body: FeedCreate, service: FeedServiceDep, response: Response) -> FeedResponse:
    try:
        feed, outcome = service.add(str(body.url))
    except NoFeedFoundError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    except FeedUnreachableError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from None
    if outcome is not AddOutcome.CREATED:
        response.status_code = status.HTTP_200_OK
    return FeedResponse.model_validate(feed)


@router.post(
    "/feeds/import",
    response_model=list[ImportResult],
    responses={422: {"model": ErrorDetail, "description": "Not an OPML file, or over 1 MB"}},
)
def import_feeds(body: OpmlImport, service: FeedServiceDep) -> list[ImportResult]:
    """Adds every feed in an OPML export, one after another (slow for big files).

    Always 200 for OPML: a feed's failure is in its row's `status`.
    """
    try:
        rows = service.import_opml(body.opml)
    except OpmlParseError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from None
    return [ImportResult.model_validate(r) for r in rows]


@router.get(
    "/feeds/{feed_id}",
    response_model=FeedResponse,
    responses={404: {"model": ErrorDetail, "description": "No such feed"}},
)
def get_feed(feed_id: int, service: FeedServiceDep) -> FeedResponse:
    """Any feed, followed or not: candidates and removed feeds open by id too."""
    try:
        return FeedResponse.model_validate(service.get(feed_id))
    except FeedNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feed not found") from None


@router.delete(
    "/feeds/{feed_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses={404: {"model": ErrorDetail, "description": "No such feed"}},
)
def remove_feed(feed_id: int, service: FeedServiceDep) -> None:
    """Soft delete: the feed stops being polled, its articles are kept. Removing twice is fine."""
    try:
        service.remove(feed_id)
    except FeedNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feed not found") from None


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


@router.post(
    "/feeds/{feed_id}/backfill",
    response_model=BackfillResponse,
    responses={
        404: {"model": ErrorDetail, "description": "No such feed"},
        409: {
            "model": ErrorDetail,
            "description": "Feed was removed, or has no sitemap, archive page or Blogger archive",
        },
        502: {
            "model": ErrorDetail,
            "description": "A page or sitemap failed; stored posts stay and the next call resumes",
        },
    },
)
def backfill_feed(feed_id: int, service: IngestionServiceDep) -> BackfillResponse:
    """Loads older posts inside the request: a Blogger feed's whole archive (slow for big blogs),
    any other feed's next batch of sitemap posts."""
    try:
        result = service.backfill_by_id(feed_id)
    except FeedNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Feed not found") from None
    except FeedRemovedError:
        raise HTTPException(status.HTTP_409_CONFLICT, "Feed was removed") from None
    except BackfillUnsupportedError:
        raise HTTPException(
            status.HTTP_409_CONFLICT, "Feed has no sitemap, archive page or Blogger archive"
        ) from None
    except BackfillFailedError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from None
    return BackfillResponse.model_validate(result)
