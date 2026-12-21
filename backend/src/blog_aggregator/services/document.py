from dataclasses import dataclass
from datetime import datetime

from blog_aggregator.models import Document, FeedStatus, Rating
from blog_aggregator.repos.document import DocumentRepo, DocumentSort
from blog_aggregator.repos.rating import RatingRepo
from blog_aggregator.services.topics import Topic, load_topics

__all__ = ["DocumentList", "DocumentNotFoundError", "DocumentService", "DocumentSort", "TopicScore"]

# Removed feeds' documents stay in the DB but drop out of the list; they still open by id.
HIDDEN = FeedStatus.REMOVED


class DocumentNotFoundError(Exception):
    pass


@dataclass(frozen=True)
class TopicScore:
    topic: str
    name: str
    score: float
    model: str | None
    scored_at: datetime


@dataclass(frozen=True)
class DocumentList:
    items: list[Document]
    total: int
    top_topics: dict[int, TopicScore]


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
        items = self._repo.list_page(feed_id, limit, offset, exclude_feed_status=HIDDEN, sort=sort)
        latest = self._ratings.latest_by_document(
            [t.dimension for t in self._topics], [d.id for d in items]
        )
        return DocumentList(
            items=items,
            total=self._repo.count(feed_id, exclude_feed_status=HIDDEN),
            # max keeps the first of equal scores: ties go to the earlier topic in the file
            top_topics={
                doc_id: max(scores, key=lambda s: s.score)
                for doc_id, ratings in latest.items()
                if (scores := self._scores(ratings))
            },
        )

    def get_document(self, document_id: int) -> Document:
        document = self._repo.get(document_id)
        if document is None:
            raise DocumentNotFoundError(document_id)
        return document

    def topic_scores(self, document: Document) -> list[TopicScore]:
        """Latest score per current topic, in topic-file order; unscored topics are left out."""
        return self._scores(self._ratings.latest(document.id))

    def _scores(self, latest: dict[str, Rating]) -> list[TopicScore]:
        return [
            TopicScore(t.key, t.name, r.score, r.model, r.created_at)
            for t in self._topics
            if (r := latest.get(t.dimension)) is not None
        ]
