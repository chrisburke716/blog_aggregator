import threading
from collections.abc import Callable
from contextlib import suppress
from pathlib import Path

import httpx2 as httpx
import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.ingestion.opml import OpmlParseError
from blog_aggregator.models import Document, DocumentLink, Feed, FeedStatus, LinkStatus
from blog_aggregator.repos.feed import FeedRepo
from blog_aggregator.services.document import DocumentService
from blog_aggregator.services.feed import (
    AddOutcome,
    FeedService,
    FeedUnreachableError,
    ImportStatus,
    NoFeedFoundError,
)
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
    feed, outcome = service(session, {FEED_URL: MURAT}).add(FEED_URL)

    assert outcome is AddOutcome.CREATED
    assert feed.feed_url == FEED_URL
    assert feed.status is FeedStatus.ACTIVE
    assert feed.title == "Metadata"
    assert feed.last_fetch_status == "ok"
    assert counts(session) == (1, 3)


def test_adding_a_homepage_stores_the_discovered_feed_url(session: Session) -> None:
    feed, outcome = service(session, {HOME: HOMEPAGE, FEED_URL: MURAT}).add(HOME)

    assert outcome is AddOutcome.CREATED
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

    feed, outcome = service(session, {HOME: page, FEED_URL: MURAT}).add(HOME)

    assert (feed.id, outcome) == (existing.id, AddOutcome.ALREADY_FOLLOWING)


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
    feed, outcome = FeedService(session, racing).add(FEED_URL)

    assert outcome is AddOutcome.ALREADY_FOLLOWING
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

    feed, outcome = service(session, {}).add(FEED_URL)

    assert outcome is AddOutcome.ALREADY_FOLLOWING
    assert feed.id == existing.id
    assert feed.last_fetched_at is None
    assert counts(session) == (1, 0)


@pytest.mark.parametrize("status", [FeedStatus.REMOVED, FeedStatus.PAUSED, FeedStatus.CANDIDATE])
def test_readding_an_inactive_feed_makes_it_active_and_refreshes_it(
    session: Session, make_feed: Callable[..., Feed], status: FeedStatus
) -> None:
    existing = make_feed(feed_url=FEED_URL, status=status)
    session.commit()

    feed, outcome = service(session, {FEED_URL: MURAT}).add(FEED_URL)

    assert outcome is AddOutcome.REFOLLOWED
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
    documents = DocumentService(session)
    assert old.id not in {d.id for d in documents.list_documents(None, 50, 0).items}

    service(session, {FEED_URL: MURAT}).add(FEED_URL)

    assert old.id in {d.id for d in documents.list_documents(None, 50, 0).items}


def test_homepage_whose_feed_already_exists_returns_the_existing_feed(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    existing = make_feed(feed_url=FEED_URL)
    session.commit()

    feed, outcome = service(session, {HOME: HOMEPAGE, FEED_URL: MURAT}).add(HOME)

    assert outcome is AddOutcome.ALREADY_FOLLOWING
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


OTHER_URL = "https://other.example.com/feed.xml"
DOWN_URL = "https://down.example.com/feed.xml"
REMOVED_URL = "https://removed.example.com/feed.xml"


def opml(*urls: str) -> str:
    outlines = "".join(f'<outline type="rss" xmlUrl="{u}"/>' for u in urls)
    return f'<?xml version="1.0"?><opml version="2.0"><body>{outlines}</body></opml>'


def test_import_reports_each_feed_in_file_order(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    followed = make_feed(feed_url=FEED_URL)
    removed = make_feed(feed_url=REMOVED_URL, status=FeedStatus.REMOVED)
    session.commit()
    pages: dict[str, bytes | str] = {OTHER_URL: MURAT, REMOVED_URL: MURAT}

    rows = service(session, pages).import_opml(opml(OTHER_URL, FEED_URL, REMOVED_URL, DOWN_URL))

    assert [(r.url, r.status) for r in rows] == [
        (OTHER_URL, ImportStatus.ADDED),
        (FEED_URL, ImportStatus.ALREADY_FOLLOWING),
        (REMOVED_URL, ImportStatus.ADDED),
        (DOWN_URL, ImportStatus.FAILED),
    ]
    assert all(type(r.status) is ImportStatus for r in rows)
    session.expire_all()  # imported in the pool's own sessions
    assert rows[1].feed is not None and rows[1].feed.id == followed.id
    assert rows[2].feed is not None and rows[2].feed.id == removed.id
    assert removed.status is FeedStatus.ACTIVE
    assert rows[3].feed is None
    assert rows[3].error is not None and "HTTP 404" in rows[3].error
    assert rows[0].error is None


def test_import_failure_keeps_feeds_before_it_and_continues(
    session: Session, engine: Engine
) -> None:
    rows = service(session, {OTHER_URL: MURAT, FEED_URL: MURAT}).import_opml(
        opml(OTHER_URL, DOWN_URL, FEED_URL)
    )
    session.rollback()

    assert [r.status for r in rows] == [ImportStatus.ADDED, ImportStatus.FAILED, ImportStatus.ADDED]
    with Session(engine) as fresh:
        assert set(fresh.scalars(select(Feed.feed_url))) == {OTHER_URL, FEED_URL}


def test_import_no_feed_found_is_a_failed_row(session: Session) -> None:
    rows = service(session, {HOME: b"<html>no feed</html>"}).import_opml(opml(HOME))

    assert rows[0].status is ImportStatus.FAILED
    assert rows[0].error == f"No feed found at {HOME}"


def test_import_non_http_url_fails_without_fetching(session: Session) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise AssertionError(f"fetched {request.url}")

    refusing = FeedClient(httpx.Client(transport=httpx.MockTransport(refuse)))
    rows = FeedService(session, refusing).import_opml(opml("ftp://example.com/feed.xml"))

    assert [(r.url, r.status, r.error) for r in rows] == [
        ("ftp://example.com/feed.xml", ImportStatus.FAILED, "Not an http(s) URL")
    ]


def test_import_of_text_that_is_not_opml_raises_and_adds_nothing(session: Session) -> None:
    with pytest.raises(OpmlParseError):
        service(session, {FEED_URL: MURAT}).import_opml("<html>not opml</html>")
    assert counts(session) == (0, 0)


def test_import_unexpected_error_is_a_failed_row_and_the_rest_continue(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    real_refresh = IngestionService.refresh

    def refresh(self: IngestionService, feed: Feed) -> object:
        if feed.feed_url == OTHER_URL:
            raise RuntimeError("boom")
        return real_refresh(self, feed)

    monkeypatch.setattr(IngestionService, "refresh", refresh)
    rows = service(session, {OTHER_URL: MURAT, FEED_URL: MURAT}).import_opml(
        opml(OTHER_URL, FEED_URL)
    )

    assert [(r.status, r.error) for r in rows] == [
        (ImportStatus.FAILED, "unexpected error"),
        (ImportStatus.ADDED, None),
    ]


def test_import_adds_feeds_in_parallel(session: Session) -> None:
    both_fetching = threading.Barrier(2, timeout=2)  # breaks, failing the adds, if sequential
    fetched: set[str] = set()

    def handle(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url not in fetched:  # only the first fetch of each; the refresh fetches again
            fetched.add(url)
            both_fetching.wait()
        return httpx.Response(200, content=MURAT)

    parallel = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))
    rows = FeedService(session, parallel).import_opml(opml(OTHER_URL, FEED_URL))

    assert [r.status for r in rows] == [ImportStatus.ADDED, ImportStatus.ADDED]


def test_import_of_a_homepage_and_its_feed_url_adds_one_feed(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    both_inserting = threading.Barrier(2, timeout=2)
    real_add = FeedRepo.add

    def add(self: FeedRepo, feed: Feed) -> Feed:
        with suppress(threading.BrokenBarrierError):
            both_inserting.wait()  # both have looked the URL up and found nothing
        return real_add(self, feed)

    monkeypatch.setattr(FeedRepo, "add", add)
    rows = service(session, {HOME: HOMEPAGE, FEED_URL: MURAT}).import_opml(opml(HOME, FEED_URL))

    assert sorted(r.status for r in rows) == [ImportStatus.ADDED, ImportStatus.ALREADY_FOLLOWING]
    assert rows[0].feed is not None and rows[1].feed is not None
    assert rows[0].feed.id == rows[1].feed.id
    assert counts(session)[0] == 1


def test_an_insert_error_that_is_not_a_parallel_add_is_raised(
    session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    def add(self: FeedRepo, feed: Feed) -> Feed:
        raise IntegrityError("INSERT", {}, Exception("CHECK constraint failed"))

    monkeypatch.setattr(FeedRepo, "add", add)

    with pytest.raises(IntegrityError):
        service(session, {FEED_URL: MURAT}).add(FEED_URL)


def test_get_returns_a_feed_of_any_status(session: Session, make_feed: Callable[..., Feed]) -> None:
    candidate = make_feed(status=FeedStatus.CANDIDATE)
    removed = make_feed(status=FeedStatus.REMOVED)

    assert service(session, {}).get(candidate.id) is candidate
    assert service(session, {}).get(removed.id) is removed


def test_get_unknown_feed_raises_not_found(session: Session) -> None:
    with pytest.raises(FeedNotFoundError):
        service(session, {}).get(999)


def test_graph_nodes_are_sized_by_incoming_linking_articles(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    murat, hamel = make_feed(), make_feed()
    other = make_feed(status=FeedStatus.CANDIDATE)
    for source, target_feed in [(murat, other), (murat, other), (hamel, other), (murat, hamel)]:
        link(session, make_document(feed=source), make_document(feed=target_feed))
    session.commit()

    graph = service(session, {}).graph()

    assert {node.feed.id: node.cited for node in graph.nodes} == {
        murat.id: 0,
        hamel.id: 1,
        other.id: 3,
    }
    assert sorted(graph.edges) == sorted(
        [(murat.id, other.id, 2), (hamel.id, other.id, 1), (murat.id, hamel.id, 1)]
    )


def test_graph_hides_candidates_cited_once_and_their_edges(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    murat, hamel = make_feed(), make_feed()
    once, twice_one_source, two_sources = (make_feed(status=FeedStatus.CANDIDATE) for _ in range(3))
    for source, target_feed in [
        (murat, once),
        (murat, twice_one_source),
        (murat, twice_one_source),
        (murat, two_sources),
        (hamel, two_sources),
    ]:
        link(session, make_document(feed=source), make_document(feed=target_feed))
    session.commit()

    graph = service(session, {}).graph()

    cited = {node.feed.id: node.cited for node in graph.nodes}
    assert cited == {murat.id: 0, hamel.id: 0, twice_one_source.id: 2, two_sources.id: 2}
    assert sorted(graph.edges) == sorted(
        [
            (murat.id, twice_one_source.id, 2),
            (murat.id, two_sources.id, 1),
            (hamel.id, two_sources.id, 1),
        ]
    )


def test_graph_shows_every_followed_feed_linked_or_not(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    citing_only_hidden = make_feed()
    lonely = make_feed(status=FeedStatus.PAUSED)
    make_feed(status=FeedStatus.REMOVED)
    make_feed(status=FeedStatus.CANDIDATE)
    hidden = make_feed(status=FeedStatus.CANDIDATE)
    link(session, make_document(feed=citing_only_hidden), make_document(feed=hidden))
    session.commit()

    graph = service(session, {}).graph()

    assert {node.feed.id: node.cited for node in graph.nodes} == {
        citing_only_hidden.id: 0,
        lonely.id: 0,
    }
    assert graph.edges == []


def link(session: Session, source: Document, target: Document) -> None:
    session.add(
        DocumentLink(
            from_document_id=source.id,
            url=target.url,
            status=LinkStatus.ARTICLE,
            target_document_id=target.id,
        )
    )
    session.flush()
