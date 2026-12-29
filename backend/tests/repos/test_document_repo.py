from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from sqlalchemy import Engine, delete, inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from blog_aggregator.models import (
    ContentStatus,
    Document,
    DocumentSource,
    Feed,
    FeedStatus,
    Triage,
)
from blog_aggregator.repos.document import DocumentRepo, DocumentSort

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
    assert repo.find_by_url("https://x.example.com/p", feed_id=a.id) is doc
    assert repo.find_by_url("https://x.example.com/p", feed_id=b.id) is None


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


def _feedless(session: Session, **overrides: object) -> Document:
    doc = Document(
        source=DocumentSource.LINK,
        dedupe_key="link-1",
        url="https://elsewhere.example.com/post",
        content_status=ContentStatus.FULL,
        **overrides,
    )
    session.add(doc)
    session.flush()
    return doc


def test_list_is_newest_first_with_undated_documents_placed_by_created_at(
    session: Session, make_document: Callable[..., Document]
) -> None:
    old = make_document(published_at=datetime(2026, 1, 1, tzinfo=UTC))
    undated = make_document(published_at=None, created_at=datetime(2026, 6, 1, tzinfo=UTC))
    new = make_document(published_at=datetime(2026, 12, 1, tzinfo=UTC))
    tie_a = make_document(published_at=datetime(2026, 3, 1, tzinfo=UTC))
    tie_b = make_document(published_at=datetime(2026, 3, 1, tzinfo=UTC))

    got = DocumentRepo(session).list_page(
        feed_id=None, limit=10, offset=0, exclude_feed_status=FeedStatus.REMOVED
    )

    assert [d.id for d in got] == [new.id, undated.id, tie_b.id, tie_a.id, old.id]


def test_list_and_count_exclude_only_the_given_feed_status(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    removed = make_document(feed=make_feed(status=FeedStatus.REMOVED))
    shown = {
        make_document(feed=make_feed(status=FeedStatus.ACTIVE)).id,
        make_document(feed=make_feed(status=FeedStatus.PAUSED)).id,
        make_document(feed=make_feed(status=FeedStatus.CANDIDATE)).id,
        _feedless(session).id,
    }
    repo = DocumentRepo(session)

    ids = {
        d.id
        for d in repo.list_page(
            feed_id=None, limit=10, offset=0, exclude_feed_status=FeedStatus.REMOVED
        )
    }

    assert ids == shown
    assert removed.id not in ids
    assert repo.count(feed_id=None, exclude_feed_status=FeedStatus.REMOVED) == 4


def test_feed_filter_keeps_that_feeds_documents_and_hides_a_removed_feed(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    feed = make_feed()
    mine = make_document(feed=feed)
    make_document()
    gone = make_feed(status=FeedStatus.REMOVED)
    make_document(feed=gone)
    repo = DocumentRepo(session)

    assert [
        d.id
        for d in repo.list_page(
            feed_id=feed.id, limit=10, offset=0, exclude_feed_status=FeedStatus.REMOVED
        )
    ] == [mine.id]
    assert repo.count(feed_id=feed.id, exclude_feed_status=FeedStatus.REMOVED) == 1
    assert (
        repo.list_page(feed_id=gone.id, limit=10, offset=0, exclude_feed_status=FeedStatus.REMOVED)
        == []
    )
    assert repo.count(feed_id=gone.id, exclude_feed_status=FeedStatus.REMOVED) == 0


def test_pages_cover_the_list_without_gaps_or_repeats(
    session: Session, make_document: Callable[..., Document]
) -> None:
    for _ in range(5):
        make_document(published_at=datetime(2026, 3, 1, tzinfo=UTC))
    repo = DocumentRepo(session)
    everything = [
        d.id
        for d in repo.list_page(
            feed_id=None, limit=10, offset=0, exclude_feed_status=FeedStatus.REMOVED
        )
    ]

    pages = [
        [
            d.id
            for d in repo.list_page(
                feed_id=None, limit=2, offset=off, exclude_feed_status=FeedStatus.REMOVED
            )
        ]
        for off in (0, 2, 4)
    ]

    assert [i for page in pages for i in page] == everything
    assert len(everything) == 5


def test_list_leaves_body_columns_unloaded(
    session: Session, engine: Engine, make_document: Callable[..., Document]
) -> None:
    make_document(content_html="<p>hi</p>")
    session.commit()

    with Session(engine) as fresh:
        (got,) = DocumentRepo(fresh).list_page(
            feed_id=None, limit=10, offset=0, exclude_feed_status=FeedStatus.REMOVED
        )
        assert set(BODY_COLUMNS) <= inspect(got).unloaded


def test_state_filters_apply_to_the_page_and_the_count(
    session: Session, make_document: Callable[..., Document]
) -> None:
    when = datetime(2026, 12, 1, tzinfo=UTC)
    suggestion = make_document(priority=0.5)
    make_document()  # unscored
    make_document(priority=0.5, triage=Triage.SAVED, triaged_at=when)
    make_document(priority=0.5, triage=Triage.DISMISSED, triaged_at=when)
    make_document(priority=0.5, done_at=when)
    repo = DocumentRepo(session)
    filters = {"triage": Triage.NEW, "done": False, "scored": True}

    page = repo.list_page(
        feed_id=None, limit=10, offset=0, exclude_feed_status=FeedStatus.REMOVED, **filters
    )

    assert [d.id for d in page] == [suggestion.id]
    assert repo.count(feed_id=None, exclude_feed_status=FeedStatus.REMOVED, **filters) == 1
    assert repo.count(feed_id=None, exclude_feed_status=FeedStatus.REMOVED) == 5
    assert repo.count(feed_id=None, exclude_feed_status=FeedStatus.REMOVED, done=True) == 1
    assert repo.count(feed_id=None, exclude_feed_status=FeedStatus.REMOVED, scored=False) == 1


@pytest.mark.parametrize("sort", [DocumentSort.TRIAGED, DocumentSort.DONE])
def test_state_sorts_put_the_latest_move_first_and_unset_last(
    session: Session, make_document: Callable[..., Document], sort: DocumentSort
) -> None:
    column = "triaged_at" if sort is DocumentSort.TRIAGED else "done_at"
    unset = make_document(published_at=datetime(2026, 12, 1, tzinfo=UTC))
    early = make_document(**{column: datetime(2026, 1, 1, tzinfo=UTC)})
    late = make_document(**{column: datetime(2026, 6, 1, tzinfo=UTC)})

    got = DocumentRepo(session).list_page(
        feed_id=None, limit=10, offset=0, exclude_feed_status=FeedStatus.REMOVED, sort=sort
    )

    assert [d.id for d in got] == [late.id, early.id, unset.id]


def test_find_by_url_matches_the_normalized_url_in_any_feed(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(url="https://x.example.com/post/")
    make_document(url="https://x.example.com/post/2")
    repo = DocumentRepo(session)

    assert repo.find_by_url("https://x.example.com/post") is doc
    assert repo.find_by_url("https://x.example.com/other") is None


def test_find_by_url_can_require_a_source(
    session: Session, make_document: Callable[..., Document]
) -> None:
    feed_doc = make_document(url="https://x.example.com/p")
    repo = DocumentRepo(session)

    assert repo.find_by_url("https://x.example.com/p", feed_id=feed_doc.feed_id) is feed_doc
    assert (
        repo.find_by_url(
            "https://x.example.com/p", feed_id=feed_doc.feed_id, sources=[DocumentSource.LINK]
        )
        is None
    )


def test_pending_link_extraction_is_active_feed_articles_since_with_content_not_yet_extracted(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    since = datetime(2022, 11, 1, tzinfo=UTC)
    new = datetime(2023, 1, 1, tzinfo=UTC)
    active, candidate = make_feed(), make_feed(status=FeedStatus.CANDIDATE)
    wanted = make_document(active, published_at=new, content_html="<p>x</p>")
    make_document(active, published_at=datetime(2022, 10, 31, tzinfo=UTC), content_html="<p>x</p>")
    make_document(active, published_at=None, content_html="<p>x</p>")
    make_document(active, published_at=new, content_html=None)
    make_document(active, published_at=new, content_html="<p>x</p>", links_extracted_at=new)
    make_document(candidate, published_at=new, content_html="<p>x</p>")

    assert DocumentRepo(session).pending_link_extraction(since) == [wanted]


def test_followed_filter_splits_followed_feeds_from_candidates_on_page_and_count(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    active = make_document(feed=make_feed(status=FeedStatus.ACTIVE))
    paused = make_document(feed=make_feed(status=FeedStatus.PAUSED))
    linked = make_document(feed=make_feed(status=FeedStatus.CANDIDATE), source=DocumentSource.LINK)
    make_document(feed=make_feed(status=FeedStatus.REMOVED))
    repo = DocumentRepo(session)
    hide = FeedStatus.REMOVED

    def ids(followed: bool) -> set[int]:
        page = repo.list_page(
            feed_id=None, limit=10, offset=0, followed=followed, exclude_feed_status=hide
        )
        return {d.id for d in page}

    assert ids(True) == {active.id, paused.id}
    assert ids(False) == {linked.id}
    assert repo.count(feed_id=None, followed=True, exclude_feed_status=hide) == 2
    assert repo.count(feed_id=None, followed=False, exclude_feed_status=hide) == 1
