from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from blog_aggregator.api.deps import DocumentServiceDep, LabelServiceDep, NoteServiceDep
from blog_aggregator.api.schemas.document import (
    DocumentDetail,
    DocumentPage,
    DocumentSummary,
    NoteLink,
    TopicScore,
)
from blog_aggregator.api.schemas.feed import ErrorDetail
from blog_aggregator.api.schemas.label import ArticleLabel
from blog_aggregator.models import Triage
from blog_aggregator.services.document import (
    DocumentAction,
    DocumentNotFoundError,
    DocumentSort,
    InvalidMoveError,
)
from blog_aggregator.services.note import NotesFolderError

router = APIRouter(tags=["documents"])


@router.get("/documents", response_model=DocumentPage)
def list_documents(
    service: DocumentServiceDep,
    feed_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    sort: DocumentSort = DocumentSort.NEWEST,
    triage: Triage | None = None,
    done: bool | None = None,
    scored: bool | None = None,
    followed: bool | None = None,
) -> DocumentPage:
    """Filters combine with AND. `done` and `scored` mean done_at / priority is set.
    `followed=true` keeps followed feeds' articles, `false` only candidate feeds' (linked articles).
    """
    documents = service.list_documents(
        feed_id, limit, offset, sort, triage=triage, done=done, scored=scored, followed=followed
    )
    page = DocumentPage.model_validate(documents)
    for item in page.items:
        if (top := documents.top_topics.get(item.id)) is not None:
            item.top_topic = TopicScore.model_validate(top)
    return page


@router.get(
    "/documents/{document_id}",
    response_model=DocumentDetail,
    responses={404: {"description": "No such document"}},
)
def get_document(
    document_id: int, service: DocumentServiceDep, labels: LabelServiceDep
) -> DocumentDetail:
    try:
        document = service.get_document(document_id)
    except DocumentNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found") from None
    detail = DocumentDetail.model_validate(document)
    detail.scores = [TopicScore.model_validate(s) for s in service.topic_scores(document)]
    detail.labels = [ArticleLabel.model_validate(x) for x in labels.for_document(document_id)]
    links, linked_from = service.links(document)
    detail.links = [DocumentSummary.model_validate(d) for d in links]
    detail.linked_from = [DocumentSummary.model_validate(d) for d in linked_from]
    return detail


# Before the {action} route, which would match "note" too.
@router.post(
    "/documents/{document_id}/note",
    response_model=NoteLink,
    responses={
        404: {"model": ErrorDetail, "description": "No such document"},
        503: {"model": ErrorDetail, "description": "The notes folder isn't set or can't be used"},
    },
)
def open_note(document_id: int, service: NoteServiceDep) -> NoteLink:
    """Find the article's Obsidian note, or create it, and return the link that opens it."""
    try:
        return NoteLink(obsidian_url=service.open_note(document_id))
    except DocumentNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found") from None
    except NotesFolderError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc)) from None


@router.post(
    "/documents/{document_id}/{action}",
    response_model=DocumentSummary,
    responses={
        404: {"model": ErrorDetail, "description": "No such document"},
        409: {"model": ErrorDetail, "description": "The article's triage state doesn't allow it"},
    },
)
def act_on_document(
    document_id: int, action: DocumentAction, service: DocumentServiceDep
) -> DocumentSummary:
    """Triage moves: save (new), dismiss (new, saved), unsave (saved), undismiss (dismissed).
    Repeating a triage move is a 409.

    done, undone and opened work in any triage state, and repeating them changes nothing
    (done and opened keep the first time).
    """
    try:
        document = service.act(document_id, action)
    except DocumentNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found") from None
    except InvalidMoveError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from None
    return DocumentSummary.model_validate(document)
