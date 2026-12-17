from typing import Annotated

from fastapi import APIRouter, HTTPException, Query, status

from blog_aggregator.api.deps import DocumentServiceDep
from blog_aggregator.api.schemas.document import DocumentDetail, DocumentPage
from blog_aggregator.services.document import DocumentNotFoundError

router = APIRouter(tags=["documents"])


@router.get("/documents", response_model=DocumentPage)
def list_documents(
    service: DocumentServiceDep,
    feed_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> DocumentPage:
    return DocumentPage.model_validate(service.list_documents(feed_id, limit, offset))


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
    return DocumentDetail.model_validate(document)
