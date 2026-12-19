import threading
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

import httpx2 as httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.models import Document, Feed, FeedStatus
from blog_aggregator.services.ingestion import IngestionService, RefreshStatus

FEEDS = Path(__file__).parent.parent / "fixtures" / "feeds"
MURAT = (FEEDS / "murat_atom.xml").read_bytes()
HAMEL_DESC = (FEEDS / "hamel_description_rss.xml").read_bytes()
HAMEL_FEED = "https://hamel.example.com/index.xml"
JUDGES_URL = "https://hamel.example.com/blog/posts/judges/"
MURAT_FEED = "https://murat.example.com/feeds/posts/default"
WAIT = 10
Handler = Callable[[httpx.Request], httpx.Response]


def docs_of(session: Session, feed: Feed) -> int:
    stmt = select(func.count()).select_from(Document).where(Document.feed_id == feed.id)
    return session.scalar(stmt) or 0


def test_a_slow_feed_does_not_hold_up_another_feeds_refresh(
    session: Session, session_factory: sessionmaker[Session], make_feed: Callable[..., Feed]
) -> None:
    slow = make_feed(feed_url=HAMEL_FEED)
    fast = make_feed(feed_url=MURAT_FEED)
    session.commit()
    stuck, release = threading.Event(), threading.Event()

    def handle(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == JUDGES_URL:  # an article page, fetched after the slow feed stored entries
            stuck.set()
            release.wait(WAIT)
            return httpx.Response(404)
        body = {HAMEL_FEED: HAMEL_DESC, MURAT_FEED: MURAT}.get(url)
        return httpx.Response(200, content=body) if body else httpx.Response(404)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))

    def refresh(feed_id: int, results: list[RefreshStatus]) -> None:
        with session_factory() as own:
            results.append(IngestionService(own, client).refresh_by_id(feed_id).status)

    slow_result: list[RefreshStatus] = []
    fast_result: list[RefreshStatus] = []
    slow_thread = threading.Thread(target=refresh, args=(slow.id, slow_result))
    slow_thread.start()
    try:
        assert stuck.wait(WAIT)
        fast_thread = threading.Thread(target=refresh, args=(fast.id, fast_result))
        fast_thread.start()
        fast_thread.join(WAIT)
        assert fast_result == [RefreshStatus.OK]
    finally:
        release.set()
        slow_thread.join(WAIT)

    assert slow_result == [RefreshStatus.OK]
    assert docs_of(session, fast) == 3
    assert docs_of(session, slow) == 5


def test_parallel_refreshes_of_one_feed_store_each_document_once(
    session: Session, session_factory: sessionmaker[Session], make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(feed_url=MURAT_FEED)
    session.commit()
    both_fetching = threading.Barrier(2, timeout=1)

    def handle(_: httpx.Request) -> httpx.Response:
        with suppress(threading.BrokenBarrierError):
            both_fetching.wait()  # overlaps the two refreshes when nothing serializes them
        return httpx.Response(200, content=MURAT)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))
    errors: list[BaseException] = []

    def refresh() -> None:
        try:
            with session_factory() as own:
                IngestionService(own, client).refresh_by_id(feed.id)
        except BaseException as exc:
            errors.append(exc)

    threads = [threading.Thread(target=refresh) for _ in range(2)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(WAIT)

    assert errors == []
    assert docs_of(session, feed) == 3


def test_refresh_all_fetches_feeds_in_parallel(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feeds = [make_feed(), make_feed()]
    session.commit()
    both_fetching = threading.Barrier(2, timeout=2)  # breaks, failing the fetches, if sequential

    def handle(_: httpx.Request) -> httpx.Response:
        both_fetching.wait()
        return httpx.Response(200, content=MURAT)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))
    results = IngestionService(session, client).refresh_all()

    assert [(r.feed_id, r.status) for r in results] == [(f.id, RefreshStatus.OK) for f in feeds]


def blogger_feed(session: Session, make_feed: Callable[..., Feed]) -> Feed:
    feed = make_feed(adapter="blogger")
    session.commit()
    return feed


def test_a_backfill_stops_between_pages_when_asked(
    session: Session, make_feed: Callable[..., Feed], blogger_archive: Callable[..., Handler]
) -> None:
    feed = blogger_feed(session, make_feed)
    stop = threading.Event()
    archive = blogger_archive(320)

    def handle(request: httpx.Request) -> httpx.Response:
        stop.set()
        return archive(request)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))
    IngestionService(session, client).backfill_by_id(feed.id, stop)

    assert feed.backfill_state == {"next_start": 151, "done": False}


def test_a_backfill_stops_when_its_feed_is_removed(
    session: Session,
    session_factory: sessionmaker[Session],
    make_feed: Callable[..., Feed],
    blogger_archive: Callable[..., Handler],
) -> None:
    feed = blogger_feed(session, make_feed)
    archive = blogger_archive(320)

    def handle(request: httpx.Request) -> httpx.Response:
        with session_factory() as other:
            other.get_one(Feed, feed.id).status = FeedStatus.REMOVED
            other.commit()
        return archive(request)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))
    IngestionService(session, client).backfill_by_id(feed.id)

    assert docs_of(session, feed) == 150


def test_a_refresh_does_not_wait_for_a_backfill_page_being_fetched(
    session: Session,
    session_factory: sessionmaker[Session],
    make_feed: Callable[..., Feed],
    blogger_archive: Callable[..., Handler],
) -> None:
    feed = blogger_feed(session, make_feed)
    archive = blogger_archive(320)
    stuck, release = threading.Event(), threading.Event()

    def handle(request: httpx.Request) -> httpx.Response:
        if "start-index=151" in str(request.url):
            stuck.set()
            release.wait(WAIT)
        return archive(request)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))

    def backfill() -> None:
        with session_factory() as own:
            IngestionService(own, client).backfill_by_id(feed.id)

    backfilling = threading.Thread(target=backfill)
    backfilling.start()
    refreshed: list[RefreshStatus] = []
    try:
        assert stuck.wait(WAIT)
        refreshing = threading.Thread(
            target=lambda: refreshed.append(
                IngestionService(session_factory(), client).refresh_by_id(feed.id).status
            )
        )
        refreshing.start()
        refreshing.join(WAIT)
        assert refreshed == [RefreshStatus.OK]
    finally:
        release.set()
        backfilling.join(WAIT)

    assert docs_of(session, feed) == 320
