from collections.abc import Callable

import pytest
from sqlalchemy.orm import Session

from blog_aggregator.models import Document, Feed, FeedStatus, Rater, Rating, Triage
from blog_aggregator.repos.rating import RatingRepo
from blog_aggregator.services.document import (
    DocumentAction,
    DocumentNotFoundError,
    DocumentService,
    InvalidMoveError,
)
from blog_aggregator.services.topics import Topic

TOPICS = [Topic("a", "Topic A", "", "hash-a"), Topic("b", "Topic B", "", "hash-b")]


def service(session: Session) -> DocumentService:
    return DocumentService(session, TOPICS)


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


def test_a_user_rating_changes_neither_the_top_topic_nor_the_scores(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    _rate(session, doc, "relevance:a", 0.9)
    for dimension, score in [("relevance:a", 0), ("relevance:b", 1)]:
        RatingRepo(session).add(
            Rating(
                document_id=doc.id,
                dimension=dimension,
                score=score,
                scale="binary",
                rater=Rater.USER,
            )
        )

    page = service(session).list_documents(feed_id=None, limit=10, offset=0)

    assert (page.top_topics[doc.id].topic, page.top_topics[doc.id].score) == ("a", 0.9)
    assert [(s.topic, s.score) for s in service(session).topic_scores(doc)] == [("a", 0.9)]


A = DocumentAction


@pytest.mark.parametrize(
    ("start", "action", "end"),
    [
        (Triage.NEW, A.SAVE, Triage.SAVED),
        (Triage.NEW, A.DISMISS, Triage.DISMISSED),
        (Triage.SAVED, A.DISMISS, Triage.DISMISSED),
        (Triage.SAVED, A.UNSAVE, Triage.NEW),
        (Triage.DISMISSED, A.UNDISMISS, Triage.NEW),
    ],
)
def test_allowed_triage_moves_set_triaged_at_only_away_from_new(
    session: Session,
    make_document: Callable[..., Document],
    start: Triage,
    action: DocumentAction,
    end: Triage,
) -> None:
    doc = make_document()
    doc.triage = start
    session.commit()

    moved = service(session).act(doc.id, action)

    session.expire_all()
    assert (moved.triage, moved.triaged_at is None) == (end, end is Triage.NEW)


@pytest.mark.parametrize(
    ("start", "action"),
    [
        (Triage.SAVED, A.SAVE),
        (Triage.DISMISSED, A.SAVE),
        (Triage.DISMISSED, A.DISMISS),
        (Triage.NEW, A.UNSAVE),
        (Triage.DISMISSED, A.UNSAVE),
        (Triage.NEW, A.UNDISMISS),
        (Triage.SAVED, A.UNDISMISS),
    ],
)
def test_disallowed_triage_moves_raise_and_change_nothing(
    session: Session, make_document: Callable[..., Document], start: Triage, action: DocumentAction
) -> None:
    doc = make_document()
    doc.triage = start
    session.commit()

    with pytest.raises(InvalidMoveError):
        service(session).act(doc.id, action)

    session.rollback()
    assert doc.triage is start


def test_done_leaves_triage_alone_and_repeats_keep_the_first_time(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    doc.triage = Triage.DISMISSED
    session.commit()

    first = service(session).act(doc.id, A.DONE).done_at
    again = service(session).act(doc.id, A.DONE)

    assert first is not None
    assert (again.triage, again.done_at) == (Triage.DISMISSED, first)


def test_undone_clears_done_at(session: Session, make_document: Callable[..., Document]) -> None:
    doc = make_document()
    session.commit()
    service(session).act(doc.id, A.DONE)

    assert service(session).act(doc.id, A.UNDONE).done_at is None


def test_opened_keeps_the_first_time(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    session.commit()

    first = service(session).act(doc.id, A.OPENED).opened_at
    again = service(session).act(doc.id, A.OPENED).opened_at

    assert first is not None and again == first


def test_acting_on_a_missing_document_raises_not_found(session: Session) -> None:
    with pytest.raises(DocumentNotFoundError):
        service(session).act(999, A.SAVE)
