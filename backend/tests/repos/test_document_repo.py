from collections.abc import Callable

import pytest
from sqlalchemy import Engine, delete, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from blog_aggregator.models import ContentStatus, Document, DocumentSource, Feed
from blog_aggregator.repos.document import DocumentRepo

BODY_COLUMNS = ("content_raw_html", "content_html", "content_text")


def test_added_document_round_trips_with_its_feed(
    session: Session, engine: Engine, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(title="Murat")
    doc = DocumentRepo(session).add(
        Document(
            feed=feed,
            source=DocumentSource.FEED,
            dedupe_key="tag:blogger.com,1999:post-1",
            url="https://murat.example.com/2026/01/post.html",
            title="A post",
            content_status=ContentStatus.FULL,
        )
    )
    session.commit()

    with Session(engine) as fresh:
        got = DocumentRepo(fresh).get(doc.id)
        assert got is not None
        assert got.title == "A post"
        assert got.source is DocumentSource.FEED
        assert got.content_status is ContentStatus.FULL
        assert got.feed is not None
        assert got.feed.title == "Murat"


def test_duplicate_dedupe_key_in_same_feed_rejected(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    feed = make_feed()
    make_document(feed=feed, dedupe_key="k")
    with pytest.raises(IntegrityError):
        make_document(feed=feed, dedupe_key="k")


def test_same_dedupe_key_allowed_in_another_feed(make_document: Callable[..., Document]) -> None:
    make_document(dedupe_key="k")
    make_document(dedupe_key="k")  # each call makes a new feed


def test_documents_in_one_feed_may_share_a_url(
    make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    # hamel's link-out stubs all point at the site URL
    feed = make_feed()
    make_document(feed=feed, url="https://hamel.dev/")
    make_document(feed=feed, url="https://hamel.dev/")


def test_lookups_are_scoped_to_the_feed(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    a, b = make_feed(), make_feed()
    doc = make_document(feed=a, dedupe_key="k", url="https://x.example.com/p")
    repo = DocumentRepo(session)

    assert repo.get_by_dedupe_key(a.id, "k") is doc
    assert repo.get_by_dedupe_key(b.id, "k") is None
    assert repo.get_by_url(a.id, "https://x.example.com/p") is doc
    assert repo.get_by_url(b.id, "https://x.example.com/p") is None


def test_get_leaves_body_columns_unloaded_until_accessed(
    session: Session, engine: Engine, make_document: Callable[..., Document]
) -> None:
    doc = make_document(content_html="<p>hi</p>", content_text="hi")
    session.commit()

    with Session(engine) as fresh:
        got = DocumentRepo(fresh).get(doc.id)
        assert got is not None
        assert set(BODY_COLUMNS) <= inspect(got).unloaded
        assert got.content_text == "hi"


def test_hard_deleting_a_feed_with_documents_is_refused(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    session.commit()
    feed_id = doc.feed_id

    with pytest.raises(IntegrityError):
        session.execute(delete(Feed).where(Feed.id == feed_id))
    session.rollback()
    assert session.get(Document, doc.id) is not None
