from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from blog_aggregator.models import Feed, FeedStatus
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
