from collections.abc import Callable
from pathlib import Path

import httpx2 as httpx
import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.models import Document, Feed, FeedStatus
from blog_aggregator.repos.document import DocumentRepo
from blog_aggregator.services.document import DocumentService
from blog_aggregator.services.feed import FeedService, FeedUnreachableError, NoFeedFoundError
from blog_aggregator.services.ingestion import FeedNotFoundError, IngestionService

MURAT = (Path(__file__).parent.parent / "fixtures" / "feeds" / "murat_atom.xml").read_bytes()
FEED_URL = "https://blog.example.com/feed.xml"
HOME = "https://blog.example.com/"
HOMEPAGE = b'<html><head><link rel="alternate" type="application/atom+xml" href="/feed.xml">'


def site(pages: dict[str, bytes | str]) -> Callable[[httpx.Request], httpx.Response]:
    """A fake web: bytes are page bodies, a str is a redirect to that URL."""

    def handle(request: httpx.Request) -> httpx.Response:
        page = pages.get(str(request.url))
        if isinstance(page, str):
            return httpx.Response(301, headers={"Location": page})
        return httpx.Response(200, content=page) if page is not None else httpx.Response(404)

    return handle


def client(pages: dict[str, bytes | str]) -> FeedClient:
    transport = httpx.MockTransport(site(pages))
    return FeedClient(httpx.Client(transport=transport, follow_redirects=True))


def service(session: Session, pages: dict[str, bytes | str]) -> FeedService:
    return FeedService(session, client(pages))


def counts(session: Session) -> tuple[int, int]:
    return (
        session.scalar(select(func.count()).select_from(Feed)) or 0,
        session.scalar(select(func.count()).select_from(Document)) or 0,
    )


def test_adding_a_feed_url_creates_an_active_feed_and_ingests_it(session: Session) -> None:
    feed, created = service(session, {FEED_URL: MURAT}).add(FEED_URL)

    assert created
    assert feed.feed_url == FEED_URL
    assert feed.status is FeedStatus.ACTIVE
    assert feed.title == "Metadata"
    assert feed.last_fetch_status == "ok"
    assert counts(session) == (1, 3)


def test_adding_a_homepage_stores_the_discovered_feed_url(session: Session) -> None:
    feed, created = service(session, {HOME: HOMEPAGE, FEED_URL: MURAT}).add(HOME)

    assert created
    assert feed.feed_url == FEED_URL
    assert counts(session) == (1, 3)


def test_relative_feed_link_resolves_against_the_page_after_redirects(session: Session) -> None:
    pages: dict[str, bytes | str] = {
        "https://old.example.com/": "https://blog.example.com/blog/",
        "https://blog.example.com/blog/": b'<link rel="alternate" type="application/rss+xml" '
        b'href="feed.xml">',
        "https://blog.example.com/blog/feed.xml": MURAT,
    }
    feed, _ = service(session, pages).add("https://old.example.com/")

    assert feed.feed_url == "https://blog.example.com/blog/feed.xml"


def test_dead_first_feed_link_falls_back_to_the_next(session: Session) -> None:
    page = (
        b'<link rel="alternate" type="application/rss+xml" href="/gone.xml">'
        b'<link rel="alternate" type="application/atom+xml" href="/feed.xml">'
    )
    feed, _ = service(session, {HOME: page, FEED_URL: MURAT}).add(HOME)

    assert feed.feed_url == FEED_URL


def test_discovered_url_is_normalized_and_matches_an_existing_feed(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    existing = make_feed(feed_url=FEED_URL)
    session.commit()
    page = b'<link rel="alternate" type="application/atom+xml" href="https://BLOG.example.com/feed.xml">'

    feed, created = service(session, {HOME: page, FEED_URL: MURAT}).add(HOME)

    assert (feed.id, created) == (existing.id, False)


def test_non_http_feed_link_is_no_feed_found(session: Session) -> None:
    page = b'<link rel="alternate" type="application/rss+xml" href="feed://blog.example.com/x">'
    with pytest.raises(NoFeedFoundError):
        service(session, {HOME: page}).add(HOME)


def test_same_feed_added_concurrently_returns_the_other_add(
    session: Session, engine: Engine
) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        # The other request commits the same feed while this one is still fetching.
        with Session(engine) as other:
            if other.scalar(select(Feed).where(Feed.feed_url == FEED_URL)) is None:
                other.add(Feed(feed_url=FEED_URL))
                other.commit()
        return httpx.Response(200, content=MURAT)

    racing = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))
    feed, created = FeedService(session, racing).add(FEED_URL)

    assert not created
    assert feed.feed_url == FEED_URL
    assert counts(session)[0] == 1


def test_page_that_is_not_a_feed_and_links_none_creates_nothing(session: Session) -> None:
    with pytest.raises(NoFeedFoundError):
        service(session, {HOME: b"<html><title>hi</title></html>"}).add(HOME)
    assert counts(session) == (0, 0)


def test_discovered_link_that_is_not_a_feed_creates_nothing(session: Session) -> None:
    with pytest.raises(NoFeedFoundError):
        service(session, {HOME: HOMEPAGE, FEED_URL: b"<html>not a feed</html>"}).add(HOME)
    assert counts(session) == (0, 0)


def test_fetch_failure_creates_nothing(session: Session) -> None:
    with pytest.raises(FeedUnreachableError, match="HTTP 404"):
        service(session, {}).add(FEED_URL)
    assert counts(session) == (0, 0)


def test_readding_an_active_feed_returns_it_without_fetching(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    existing = make_feed(feed_url=FEED_URL)
    session.commit()

    feed, created = service(session, {}).add(FEED_URL)

    assert not created
    assert feed.id == existing.id
    assert feed.last_fetched_at is None
    assert counts(session) == (1, 0)


@pytest.mark.parametrize("status", [FeedStatus.REMOVED, FeedStatus.PAUSED, FeedStatus.CANDIDATE])
def test_readding_an_inactive_feed_makes_it_active_and_refreshes_it(
    session: Session, make_feed: Callable[..., Feed], status: FeedStatus
) -> None:
    existing = make_feed(feed_url=FEED_URL, status=status)
    session.commit()

    feed, created = service(session, {FEED_URL: MURAT}).add(FEED_URL)

    assert not created
    assert feed.id == existing.id
    assert feed.status is FeedStatus.ACTIVE
    assert counts(session) == (1, 3)


def test_readding_a_removed_feed_brings_back_its_old_articles(
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    old = make_document(feed=make_feed(feed_url=FEED_URL, status=FeedStatus.REMOVED))
    session.commit()
    documents = DocumentService(DocumentRepo(session))
    assert old.id not in {d.id for d in documents.list_documents(None, 50, 0).items}

    service(session, {FEED_URL: MURAT}).add(FEED_URL)

    assert old.id in {d.id for d in documents.list_documents(None, 50, 0).items}


def test_homepage_whose_feed_already_exists_returns_the_existing_feed(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    existing = make_feed(feed_url=FEED_URL)
    session.commit()

    feed, created = service(session, {HOME: HOMEPAGE, FEED_URL: MURAT}).add(HOME)

    assert not created
    assert feed.id == existing.id
    assert counts(session) == (1, 0)


def test_removing_a_feed_keeps_its_articles_and_stops_refreshing_it(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    feed = make_feed()
    make_document(feed=feed)
    session.commit()

    service(session, {}).remove(feed.id)

    session.refresh(feed)
    assert feed.status is FeedStatus.REMOVED
    assert counts(session) == (1, 1)
    assert IngestionService(session, client({})).refresh_all() == []


def test_removing_an_unknown_feed_raises(session: Session) -> None:
    with pytest.raises(FeedNotFoundError):
        service(session, {}).remove(999)


def test_list_shows_followed_feeds_not_removed_or_candidates(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    active = make_feed()
    paused = make_feed(status=FeedStatus.PAUSED)
    make_feed(status=FeedStatus.REMOVED)
    make_feed(status=FeedStatus.CANDIDATE)
    session.commit()

    assert [f.id for f in service(session, {}).list_followed()] == [active.id, paused.id]
