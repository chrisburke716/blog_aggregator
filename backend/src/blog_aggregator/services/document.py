from dataclasses import dataclass

from blog_aggregator.models import Document
from blog_aggregator.repos.document import DocumentRepo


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
            items=self._repo.list_visible(feed_id, limit, offset),
            total=self._repo.count_visible(feed_id),
        )

    def get_document(self, document_id: int) -> Document:
        document = self._repo.get(document_id)
        if document is None:
            raise DocumentNotFoundError(document_id)
        return document
