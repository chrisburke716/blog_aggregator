from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import assert_never

from sqlalchemy.orm import Session

from blog_aggregator.models import Document, FeedStatus, Rating, Triage
from blog_aggregator.models.base import utcnow
from blog_aggregator.repos.document import DocumentRepo, DocumentSort
from blog_aggregator.repos.link import DocumentLinkRepo
from blog_aggregator.repos.rating import RatingRepo
from blog_aggregator.services.topics import Topic, load_topics

__all__ = [
    "DocumentAction",
    "DocumentList",
    "DocumentNotFoundError",
    "DocumentService",
    "DocumentSort",
    "InvalidMoveError",
    "TopicScore",
]

# Removed feeds' documents stay in the DB but drop out of the list; they still open by id.
HIDDEN = FeedStatus.REMOVED


class DocumentNotFoundError(Exception):
    pass


class DocumentAction(StrEnum):
    SAVE = "save"
    DISMISS = "dismiss"
    UNSAVE = "unsave"
    UNDISMISS = "undismiss"
    DONE = "done"
    UNDONE = "undone"
    OPENED = "opened"


class InvalidMoveError(Exception):
    def __init__(self, action: DocumentAction, triage: Triage) -> None:
        super().__init__(f"Can't {action} a {triage} article")


# action -> (states it may start from, state it ends in); see planning/views-and-states.md.
# Repeating a move (save on saved) is deliberately invalid, unlike done/undone/opened.
_TRIAGE_MOVES = {
    DocumentAction.SAVE: ({Triage.NEW}, Triage.SAVED),
    DocumentAction.DISMISS: ({Triage.NEW, Triage.SAVED}, Triage.DISMISSED),
    DocumentAction.UNSAVE: ({Triage.SAVED}, Triage.NEW),
    DocumentAction.UNDISMISS: ({Triage.DISMISSED}, Triage.NEW),
}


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
    def __init__(self, session: Session, topics: list[Topic] | None = None) -> None:
        self._session = session
        self._repo = DocumentRepo(session)
        self._ratings = RatingRepo(session)
        self._links = DocumentLinkRepo(session)
        self._topics = load_topics() if topics is None else topics

    def list_documents(
        self,
        feed_id: int | None,
        limit: int,
        offset: int,
        sort: DocumentSort = DocumentSort.NEWEST,
        *,
        triage: Triage | None = None,
        done: bool | None = None,
        scored: bool | None = None,
        followed: bool | None = None,
    ) -> DocumentList:
        filters = {
            "exclude_feed_status": HIDDEN,
            "triage": triage,
            "done": done,
            "scored": scored,
            "followed": followed,
        }
        items = self._repo.list_page(feed_id, limit, offset, sort=sort, **filters)
        latest = self._ratings.latest_by_document(
            [t.dimension for t in self._topics], [d.id for d in items]
        )
        return DocumentList(
            items=items,
            total=self._repo.count(feed_id, **filters),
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

    def act(self, document_id: int, action: DocumentAction) -> Document:
        document = self.get_document(document_id)
        now = utcnow()
        match action:
            case (
                DocumentAction.SAVE
                | DocumentAction.DISMISS
                | DocumentAction.UNSAVE
                | DocumentAction.UNDISMISS
            ):
                allowed, target = _TRIAGE_MOVES[action]
                if document.triage not in allowed:
                    raise InvalidMoveError(action, document.triage)
                document.triage = target
                document.triaged_at = None if target is Triage.NEW else now
            case DocumentAction.DONE:
                document.done_at = document.done_at or now
            case DocumentAction.UNDONE:
                document.done_at = None
            case DocumentAction.OPENED:
                document.opened_at = document.opened_at or now
            case _:
                assert_never(action)
        self._session.commit()
        return document

    def topic_scores(self, document: Document) -> list[TopicScore]:
        """Latest score per current topic, in topic-file order; unscored topics are left out."""
        return self._scores(self._ratings.latest(document.id))

    def links(self, document: Document) -> tuple[list[Document], list[Document]]:
        """Resolved articles this document links to, and those linking to it."""
        return (
            self._links.targets(document.id, exclude_feed_status=HIDDEN),
            self._links.sources(document.id, exclude_feed_status=HIDDEN),
        )

    def _scores(self, latest: dict[str, Rating]) -> list[TopicScore]:
        return [
            TopicScore(t.key, t.name, r.score, r.model, r.created_at)
            for t in self._topics
            if (r := latest.get(t.dimension)) is not None
        ]
