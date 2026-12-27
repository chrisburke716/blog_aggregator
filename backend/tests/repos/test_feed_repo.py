from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from blog_aggregator.models import (
    Document,
    DocumentLink,
    DocumentSource,
    Feed,
    FeedStatus,
    LinkStatus,
    Triage,
)
from blog_aggregator.repos.feed import FeedRepo


def test_added_feed_round_trips(session: Session, engine: Engine) -> None:
    feed = FeedRepo(session).add(
        Feed(
            feed_url="https://murat.example.com/feeds/posts/default",
            title="Murat",
            adapter="blogger",
        )
    )
    session.commit()

    with Session(engine) as fresh:
        got = FeedRepo(fresh).get(feed.id)
        assert got is not None
        assert (got.feed_url, got.title, got.adapter) == (
            "https://murat.example.com/feeds/posts/default",
            "Murat",
            "blogger",
        )
        assert got.status is FeedStatus.ACTIVE  # an enum member, not a plain str
        assert got.backfill_state == {}
        assert got.created_at.tzinfo is UTC


def test_duplicate_feed_url_rejected(session: Session, make_feed: Callable[..., Feed]) -> None:
    make_feed(feed_url="https://a.example.com/feed")
    with pytest.raises(IntegrityError):
        FeedRepo(session).add(Feed(feed_url="https://a.example.com/feed"))


def test_get_by_url(session: Session, make_feed: Callable[..., Feed]) -> None:
    feed = make_feed(feed_url="https://a.example.com/feed")
    repo = FeedRepo(session)
    assert repo.get_by_url("https://a.example.com/feed") is feed
    assert repo.get_by_url("https://unknown.example.com/feed") is None


def test_list_active_returns_only_active_feeds(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    active = make_feed()
    for status in (FeedStatus.PAUSED, FeedStatus.CANDIDATE, FeedStatus.REMOVED):
        make_feed(status=status)
    assert FeedRepo(session).list_active() == [active]


def test_in_place_backfill_state_change_is_saved(
    session: Session, engine: Engine, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    session.commit()
    feed.backfill_state["cursor"] = 2
    session.commit()

    with Session(engine) as fresh:
        got = fresh.get(Feed, feed.id)
        assert got is not None
        assert got.backfill_state == {"cursor": 2}


def test_list_stale_returns_active_feeds_never_fetched_or_fetched_before_cutoff(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    cutoff = datetime(2026, 12, 17, 12, tzinfo=UTC)
    never = make_feed()
    old = make_feed(last_fetched_at=cutoff - timedelta(minutes=1))
    make_feed(last_fetched_at=cutoff + timedelta(minutes=1))
    make_feed(status=FeedStatus.PAUSED)
    make_feed(status=FeedStatus.REMOVED)

    assert FeedRepo(session).list_stale(cutoff) == [never, old]


def test_list_excluding_skips_given_statuses_in_id_order(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    paused = make_feed(status=FeedStatus.PAUSED)
    make_feed(status=FeedStatus.REMOVED)
    active = make_feed()

    got = FeedRepo(session).list_excluding({FeedStatus.REMOVED})

    assert [f.id for f in got] == [paused.id, active.id]


def _cite(session: Session, source: Document, target: Document) -> None:
    session.add(
        DocumentLink(
            from_document_id=source.id,
            url=target.url,
            status=LinkStatus.ARTICLE,
            target_document_id=target.id,
        )
    )
    session.flush()


def test_candidates_with_counts_count_articles_saves_and_citing_followed_feeds(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    murat, hamel = make_feed(), make_feed(status=FeedStatus.PAUSED)
    gone = make_feed(status=FeedStatus.REMOVED)
    popular = make_feed(status=FeedStatus.CANDIDATE)
    saved = make_document(feed=popular, source=DocumentSource.LINK, triage=Triage.SAVED)
    other = make_document(feed=popular, source=DocumentSource.LINK)
    for citing, target in [(murat, saved), (murat, other), (hamel, saved), (gone, saved)]:
        _cite(session, make_document(feed=citing), target)
    quiet = make_feed(status=FeedStatus.CANDIDATE)
    _cite(session, make_document(feed=murat), make_document(feed=quiet))

    rows = FeedRepo(session).candidates_with_counts()

    assert [(f.id, articles, saves, cited_by) for f, articles, saves, cited_by in rows] == [
        (popular.id, 2, 1, 2),
        (quiet.id, 1, 0, 1),
    ]


def test_candidates_sort_by_saves_then_citations_then_articles(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    followed = make_feed()
    cited = make_feed(status=FeedStatus.CANDIDATE)
    _cite(session, make_document(feed=followed), make_document(feed=cited))
    big = make_feed(status=FeedStatus.CANDIDATE)
    make_document(feed=big)
    make_document(feed=big)
    saved = make_feed(status=FeedStatus.CANDIDATE)
    make_document(feed=saved, triage=Triage.SAVED)
    empty = make_feed(status=FeedStatus.CANDIDATE)

    rows = FeedRepo(session).candidates_with_counts()

    assert [f.id for f, *_ in rows] == [saved.id, cited.id, big.id, empty.id]


def test_citation_edges_count_distinct_linking_articles_per_feed_pair(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    murat, hamel = make_feed(), make_feed(status=FeedStatus.PAUSED)
    other = make_feed(status=FeedStatus.CANDIDATE)
    first, second = make_document(feed=other), make_document(feed=other)
    twice = make_document(feed=murat)
    _cite(session, twice, first)
    _cite(session, twice, second)
    _cite(session, make_document(feed=murat), first)
    _cite(session, make_document(feed=murat), make_document(feed=hamel))

    edges = FeedRepo(session).citation_edges()

    assert sorted(edges) == sorted([(murat.id, other.id, 2), (murat.id, hamel.id, 1)])


def test_citation_edges_leave_out_self_links_unresolved_links_and_removed_feeds(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    murat, gone = make_feed(), make_feed(status=FeedStatus.REMOVED)
    other = make_feed(status=FeedStatus.CANDIDATE)
    _cite(session, make_document(feed=murat), make_document(feed=murat))
    _cite(session, make_document(feed=gone), make_document(feed=other))
    _cite(session, make_document(feed=murat), make_document(feed=gone))
    unresolved = make_document(feed=other)
    _cite(session, make_document(feed=murat), unresolved)
    session.query(DocumentLink).filter_by(target_document_id=unresolved.id).update(
        {"status": LinkStatus.PENDING}
    )

    assert FeedRepo(session).citation_edges() == []
