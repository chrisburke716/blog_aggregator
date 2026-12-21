from collections.abc import Callable

import pytest
from sqlalchemy.orm import Session

from blog_aggregator.models import Document, Feed, FeedStatus, Rater, Rating
from blog_aggregator.repos.document import DocumentRepo
from blog_aggregator.repos.rating import RatingRepo
from blog_aggregator.services.document import DocumentNotFoundError, DocumentService
from blog_aggregator.services.topics import Topic

TOPICS = [Topic("a", "Topic A", "", "hash-a"), Topic("b", "Topic B", "", "hash-b")]


def service(session: Session) -> DocumentService:
    return DocumentService(DocumentRepo(session), RatingRepo(session), TOPICS)


def _rate(session: Session, doc: Document, dimension: str, score: float) -> None:
    RatingRepo(session).add(
        Rating(document_id=doc.id, dimension=dimension, score=score, scale="prob", rater=Rater.LLM)
    )


def test_missing_document_raises_not_found(session: Session) -> None:
    with pytest.raises(DocumentNotFoundError):
        service(session).get_document(999)


def test_document_of_removed_feed_still_opens_by_id(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    doc = make_document(feed=make_feed(status=FeedStatus.REMOVED))

    assert service(session).get_document(doc.id) is doc


def test_list_returns_one_page_and_the_total_across_pages(
    session: Session, make_document: Callable[..., Document]
) -> None:
    for _ in range(3):
        make_document()

    page = service(session).list_documents(feed_id=None, limit=2, offset=0)

    assert len(page.items) == 2
    assert page.total == 3


def test_list_hides_documents_of_removed_feeds(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    make_document(feed=make_feed(status=FeedStatus.REMOVED))
    kept = make_document()

    page = service(session).list_documents(feed_id=None, limit=10, offset=0)

    assert page.items == [kept]
    assert page.total == 1


def test_list_gives_each_scored_document_its_highest_current_topic(
    session: Session, make_document: Callable[..., Document]
) -> None:
    b_wins, tie, stale, unscored = (make_document() for _ in range(4))
    _rate(session, b_wins, "relevance:a", 0.3)
    _rate(session, b_wins, "relevance:b", 0.8)
    _rate(session, tie, "relevance:a", 0.5)
    _rate(session, tie, "relevance:b", 0.5)
    _rate(session, stale, "relevance:gone", 0.99)
    _rate(session, stale, "relevance:a", 0.9)
    _rate(session, stale, "relevance:a", 0.1)

    page = service(session).list_documents(feed_id=None, limit=10, offset=0)

    assert {doc: (t.topic, t.name, t.score) for doc, t in page.top_topics.items()} == {
        b_wins.id: ("b", "Topic B", 0.8),
        tie.id: ("a", "Topic A", 0.5),
        stale.id: ("a", "Topic A", 0.1),
    }
    assert unscored.id not in page.top_topics
