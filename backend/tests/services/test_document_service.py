from collections.abc import Callable

import pytest
from sqlalchemy.orm import Session

from blog_aggregator.models import Document, Feed, FeedStatus
from blog_aggregator.repos.document import DocumentRepo
from blog_aggregator.repos.rating import RatingRepo
from blog_aggregator.services.document import DocumentNotFoundError, DocumentService


def service(session: Session) -> DocumentService:
    return DocumentService(DocumentRepo(session), RatingRepo(session))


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
