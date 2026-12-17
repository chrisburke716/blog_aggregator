from dataclasses import dataclass

from blog_aggregator.models import Document, FeedStatus
from blog_aggregator.repos.document import DocumentRepo

# Removed feeds' documents stay in the DB but drop out of the list; they still open by id.
HIDDEN = FeedStatus.REMOVED


class DocumentNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class DocumentPage:
    items: list[Document]
    total: int


class DocumentService:
    def __init__(self, repo: DocumentRepo) -> None:
        self._repo = repo

    def list_documents(self, feed_id: int | None, limit: int, offset: int) -> DocumentPage:
        return DocumentPage(
            items=self._repo.list_newest(feed_id, limit, offset, exclude_feed_status=HIDDEN),
            total=self._repo.count(feed_id, exclude_feed_status=HIDDEN),
        )

    def get_document(self, document_id: int) -> Document:
        document = self._repo.get(document_id)
        if document is None:
            raise DocumentNotFoundError(document_id)
        return document
