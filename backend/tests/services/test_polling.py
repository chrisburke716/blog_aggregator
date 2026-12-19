import threading
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import httpx2 as httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.models import Document, Feed, FeedStatus
from blog_aggregator.services import ingestion
from blog_aggregator.services.ingestion import poll_feeds

Handler = Callable[[httpx.Request], httpx.Response]
HOUR = timedelta(hours=1)
FULL_BACKFILL = {"next_start": 321, "done": True}


def poll_once(factory: sessionmaker[Session], handler: Handler) -> None:
    stop = threading.Event()
    stop.set()  # one tick, then return
    poll_feeds(
        factory, FeedClient(httpx.Client(transport=httpx.MockTransport(handler))), HOUR, stop
    )


def doc_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Document)) or 0


def test_a_tick_refreshes_active_feeds_not_fetched_within_the_interval(
    session: Session, session_factory: sessionmaker[Session], make_feed: Callable[..., Feed]
) -> None:
    now = datetime.now(UTC)
    stale = make_feed(last_fetched_at=now - 2 * HOUR)
    never = make_feed()
    make_feed(last_fetched_at=now - HOUR / 2)
    make_feed(status=FeedStatus.PAUSED)
    session.commit()
    seen: list[str] = []

    def handle(request: httpx.Request) -> httpx.Response:
        seen.append(str(request.url))
        return httpx.Response(404)

    poll_once(session_factory, handle)

    assert sorted(seen) == sorted([stale.feed_url, never.feed_url])


def test_a_tick_backfills_a_new_blogger_feed_to_the_end(
    session: Session,
    session_factory: sessionmaker[Session],
    make_feed: Callable[..., Feed],
    blogger_archive: Callable[..., Handler],
) -> None:
    feed = make_feed()  # not known to be Blogger until its first refresh
    session.commit()

    poll_once(session_factory, blogger_archive(320))

    session.refresh(feed)
    assert feed.backfill_state == FULL_BACKFILL
    assert doc_count(session) == 320


def test_a_tick_skips_finished_and_non_blogger_backfills(
    session: Session,
    session_factory: sessionmaker[Session],
    make_feed: Callable[..., Feed],
    blogger_archive: Callable[..., Handler],
) -> None:
    now = datetime.now(UTC)
    make_feed(adapter="blogger", backfill_state=FULL_BACKFILL, last_fetched_at=now)
    make_feed(last_fetched_at=now)
    session.commit()
    seen: list[int] = []

    poll_once(session_factory, blogger_archive(320, seen=seen))

    assert seen == []


def test_a_failed_backfill_page_is_retried_on_the_next_tick(
    session: Session,
    session_factory: sessionmaker[Session],
    make_feed: Callable[..., Feed],
    blogger_archive: Callable[..., Handler],
) -> None:
    feed = make_feed(adapter="blogger", last_fetched_at=datetime.now(UTC))
    session.commit()

    poll_once(session_factory, blogger_archive(320, fail_at={151}))
    assert doc_count(session) == 150

    seen: list[int] = []
    poll_once(session_factory, blogger_archive(320, seen=seen))
    assert seen[0] == 151
    session.refresh(feed)
    assert feed.backfill_state == FULL_BACKFILL
    assert doc_count(session) == 320


def test_polling_runs_again_each_tick_until_stopped(
    session: Session,
    session_factory: sessionmaker[Session],
    make_feed: Callable[..., Feed],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    make_feed()
    session.commit()
    monkeypatch.setattr(ingestion, "TICK", timedelta(milliseconds=10))
    fetches = 0
    fetched_twice = threading.Event()

    def handle(_: httpx.Request) -> httpx.Response:
        nonlocal fetches
        fetches += 1
        if fetches == 2:
            fetched_twice.set()
        return httpx.Response(404)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))
    stop = threading.Event()
    poller = threading.Thread(target=poll_feeds, args=(session_factory, client, timedelta(0), stop))
    poller.start()
    assert fetched_twice.wait(5)
    stop.set()
    poller.join(5)

    assert not poller.is_alive()
