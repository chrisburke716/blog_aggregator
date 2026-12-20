from dataclasses import dataclass
from datetime import datetime

from blog_aggregator.models import Document, FeedStatus
from blog_aggregator.repos.document import DocumentRepo, DocumentSort
from blog_aggregator.repos.rating import RatingRepo
from blog_aggregator.services.topics import Topic, load_topics

__all__ = ["DocumentList", "DocumentNotFoundError", "DocumentService", "DocumentSort", "TopicScore"]

# Removed feeds' documents stay in the DB but drop out of the list; they still open by id.
HIDDEN = FeedStatus.REMOVED


class DocumentNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class DocumentList:
    items: list[Document]
    total: int


@dataclass(frozen=True)
class TopicScore:
    topic: str
    name: str
    score: float
    model: str | None
    scored_at: datetime


class DocumentService:
    def __init__(
        self, repo: DocumentRepo, ratings: RatingRepo, topics: list[Topic] | None = None
    ) -> None:
        self._repo = repo
        self._ratings = ratings
        self._topics = load_topics() if topics is None else topics

    def list_documents(
        self,
        feed_id: int | None,
        limit: int,
        offset: int,
        sort: DocumentSort = DocumentSort.NEWEST,
    ) -> DocumentList:
        return DocumentList(
            items=self._repo.list_page(
                feed_id, limit, offset, exclude_feed_status=HIDDEN, sort=sort
            ),
            total=self._repo.count(feed_id, exclude_feed_status=HIDDEN),
        )

    def get_document(self, document_id: int) -> Document:
        document = self._repo.get(document_id)
        if document is None:
            raise DocumentNotFoundError(document_id)
        return document

    def topic_scores(self, document: Document) -> list[TopicScore]:
        """Latest score per current topic, in topic-file order; unscored topics are left out."""
        latest = self._ratings.latest(document.id)
        return [
            TopicScore(t.key, t.name, r.score, r.model, r.created_at)
            for t in self._topics
            if (r := latest.get(t.dimension)) is not None
        ]
