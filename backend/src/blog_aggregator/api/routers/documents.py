from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from blog_aggregator.api.deps import DocumentServiceDep
from blog_aggregator.api.schemas.document import DocumentDetail, DocumentPage, TopicScore
from blog_aggregator.services.document import DocumentNotFoundError, DocumentSort

router = APIRouter(tags=["documents"])


@router.get("/documents", response_model=DocumentPage)
def list_documents(
    service: DocumentServiceDep,
    feed_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    sort: DocumentSort = DocumentSort.NEWEST,
) -> DocumentPage:
    documents = service.list_documents(feed_id, limit, offset, sort)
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
def get_document(document_id: int, service: DocumentServiceDep) -> DocumentDetail:
    try:
        document = service.get_document(document_id)
    except DocumentNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found") from None
    detail = DocumentDetail.model_validate(document)
    detail.scores = [TopicScore.model_validate(s) for s in service.topic_scores(document)]
    return detail
