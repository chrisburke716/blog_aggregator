from fastapi import APIRouter, HTTPException, status

from blog_aggregator.api.deps import LabelServiceDep
from blog_aggregator.api.schemas.feed import ErrorDetail
from blog_aggregator.api.schemas.label import ArticleLabel, LabelChoice, LabelUpdate
from blog_aggregator.services.document import DocumentNotFoundError

router = APIRouter(tags=["labels"])


@router.get("/labels", response_model=list[LabelChoice])
def list_labels(service: LabelServiceDep) -> list[LabelChoice]:
    """Every scored topic, then my own labels that apply to at least one article."""
    return [LabelChoice.model_validate(c) for c in service.choices()]


@router.put(
    "/documents/{document_id}/labels",
    response_model=list[ArticleLabel],
    responses={404: {"model": ErrorDetail, "description": "No such document"}},
)
def set_label(
    document_id: int, update: LabelUpdate, service: LabelServiceDep
) -> list[ArticleLabel]:
    """Set or clear one label; returns all of the article's labels. Scores and priority don't
    change."""
    try:
        service.set(document_id, update.label, update.applies)
    except DocumentNotFoundError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found") from None
    return [ArticleLabel.model_validate(label) for label in service.for_document(document_id)]
