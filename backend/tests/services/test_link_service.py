import threading
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from conftest import FakeWeb
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from blog_aggregator.models import (
    ContentStatus,
    Document,
    DocumentLink,
    DocumentSource,
    Feed,
    FeedStatus,
    LinkStatus,
)
from blog_aggregator.repos.link import DocumentLinkRepo
from blog_aggregator.services import links as links_module
from blog_aggregator.services.links import LinkService
from blog_aggregator.services.parallel import StoppedError

RECENT = datetime(2024, 1, 1, tzinfo=UTC)
POST = "https://other.example.org/posts/1"
FEED = "https://other.example.org/feed.xml"
ROOT = "https://other.example.org/"
FEED_LINK = '<link rel="alternate" type="application/atom+xml" href="/feed.xml">'


def article_page(head: str = FEED_LINK, words: int = 200, title: str = "A post") -> bytes:
    body = " ".join(f"word{i}" for i in range(words))
    return (
        f"<html><head><title>{title}</title>"
        f"<meta property='article:published_time' content='2021-05-06'>{head}</head>"
        f"<body><article><h1>{title}</h1><p>{body}</p></article></body></html>"
    ).encode()


def atom(*entries: tuple[str, str, str]) -> bytes:
    """A feed of (guid, url, html body) entries."""
    items = "".join(
        f"<entry><id>{guid}</id><title>Feed title</title><link rel='alternate' href='{url}'/>"
        f"<published>2023-02-03T00:00:00Z</published>"
        f"<content type='html'>&lt;p&gt;{body}&lt;/p&gt;</content></entry>"
        for guid, url, body in entries
    )
    return (
        "<?xml version='1.0' encoding='utf-8'?><feed xmlns='http://www.w3.org/2005/Atom'>"
        f"<title>Other blog</title><link rel='alternate' href='{ROOT}'/>{items}</feed>"
    ).encode()


def linking(
    make_document: Callable[..., Document], feed: Feed, *urls: str, **kw: object
) -> Document:
    html = "".join(f'<a href="{u}">x</a>' for u in urls)
    return make_document(feed, **{"published_at": RECENT, "content_html": f"<p>{html}</p>", **kw})


def links(session: Session) -> dict[str, tuple[LinkStatus, int | None]]:
    rows = session.scalars(select(DocumentLink)).all()
    return {r.url: (r.status, r.target_document_id) for r in rows}


def count(session: Session, model: type) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_a_linked_article_with_a_feed_becomes_a_link_document_of_a_candidate_feed(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    source = linking(make_document, make_feed(), POST)
    web = FakeWeb({POST: article_page(), FEED: atom()})

    LinkService(session, web.client).run()

    session.expire_all()
    doc = session.scalars(select(Document).where(Document.source == DocumentSource.LINK)).one()
    assert links(session) == {POST: (LinkStatus.ARTICLE, doc.id)}
    assert doc.feed is not None
    assert doc.feed.status is FeedStatus.CANDIDATE
    assert doc.feed.feed_url == FEED
    assert doc.feed.title == "Other blog"
    assert source.links_extracted_at is not None


def test_an_article_not_in_its_feed_takes_the_page_extract_title_and_date(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    linking(make_document, make_feed(), POST)
    web = FakeWeb({POST: article_page(title="Page title"), FEED: atom()})

    LinkService(session, web.client).run()

    doc = session.scalars(select(Document).where(Document.source == DocumentSource.LINK)).one()
    assert doc.title == "Page title"
    assert doc.published_at == datetime(2021, 5, 6, 12, tzinfo=UTC)
    assert doc.content_status is ContentStatus.EXTRACTED
    assert doc.content_text is not None and "word199" in doc.content_text
    assert doc.dedupe_key == POST


def test_an_article_in_its_feed_takes_the_feed_entry_and_the_feeds_dedupe_key(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    linking(make_document, make_feed(), POST)
    web = FakeWeb({POST: article_page(), FEED: atom(("tag:other,1", POST + "/", "From the feed"))})

    LinkService(session, web.client).run()

    doc = session.scalars(select(Document).where(Document.source == DocumentSource.LINK)).one()
    assert doc.dedupe_key == "tag:other,1"
    assert doc.title == "Feed title"
    assert doc.url == POST + "/"
    assert doc.content_status is ContentStatus.FULL
    assert doc.content_text == "From the feed"


def test_pages_without_a_feed_or_without_an_article_are_recorded_and_create_nothing(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    short, bare, gone = (
        "https://short.example.org/p",
        "https://bare.example.org/p",
        "https://gone.example.org/p",
    )
    linking(make_document, make_feed(), short, bare, gone)
    web = FakeWeb({short: article_page(words=40), bare: article_page(head="")})
    feeds_before = count(session, Feed)

    LinkService(session, web.client).run()

    assert links(session) == {
        short: (LinkStatus.NOT_ARTICLE, None),
        bare: (LinkStatus.NO_FEED, None),
        gone: (LinkStatus.FAILED, None),
    }
    assert count(session, Feed) == feeds_before
    assert count(session, Document) == 1


def test_a_feed_on_the_site_root_only_is_found(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    linking(make_document, make_feed(), POST)
    web = FakeWeb({POST: article_page(head=""), ROOT: FEED_LINK.encode(), FEED: atom()})

    LinkService(session, web.client).run()

    assert links(session)[POST][0] is LinkStatus.ARTICLE


def test_skip_listed_own_site_and_known_links_are_settled_without_fetching(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    feed = make_feed()
    known = make_document(feed, url="https://known.example.org/post")
    own_known = make_document(feed, url="https://me.example.com/older")
    linking(
        make_document,
        feed,
        "https://github.com/a/b",
        "https://me.example.com/about",
        "https://known.example.org/post/",
        "https://me.example.com/older",
        url="https://me.example.com/new",
    )
    web = FakeWeb({})

    LinkService(session, web.client).run()

    assert links(session) == {
        "https://github.com/a/b": (LinkStatus.SKIPPED, None),
        "https://me.example.com/about": (LinkStatus.SKIPPED, None),
        "https://known.example.org/post": (LinkStatus.ARTICLE, known.id),
        "https://me.example.com/older": (LinkStatus.ARTICLE, own_known.id),
    }
    assert web.requested == []


def test_a_url_is_never_fetched_twice_whatever_its_result(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    gone = "https://gone.example.org/p"
    feed = make_feed()
    linking(make_document, feed, POST, gone)
    web = FakeWeb({POST: article_page(), FEED: atom()})
    service = LinkService(session, web.client)
    service.run()
    fetched = len(web.requested)

    linking(make_document, feed, POST, gone)
    service.run()

    assert len(web.requested) == fetched
    statuses = [(r.url, r.status) for r in session.scalars(select(DocumentLink))]
    assert sorted(statuses) == sorted([(POST, LinkStatus.ARTICLE), (gone, LinkStatus.FAILED)] * 2)


def test_two_articles_of_one_blog_share_one_candidate_feed(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    second = "https://other.example.org/posts/2"
    linking(make_document, make_feed(), POST, second)
    web = FakeWeb({POST: article_page(), second: article_page(), FEED: atom()})

    LinkService(session, web.client).run()

    assert count(session, Feed) == 2
    targets = {target for _, target in links(session).values()}
    assert len(targets) == 2 and None not in targets


def test_an_existing_feed_is_reused_whatever_its_status(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    followed = make_feed(feed_url=FEED)
    linking(make_document, make_feed(), POST)
    web = FakeWeb({POST: article_page(), FEED: atom()})

    LinkService(session, web.client).run()

    doc = session.scalars(select(Document).where(Document.source == DocumentSource.LINK)).one()
    assert doc.feed_id == followed.id
    assert followed.status is FeedStatus.ACTIVE
    assert count(session, Feed) == 2


def test_only_followed_feed_articles_are_mined_for_links(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    linking(make_document, make_feed(status=FeedStatus.CANDIDATE), POST)
    linking(make_document, make_feed(), POST, published_at=datetime(2020, 1, 1, tzinfo=UTC))

    LinkService(session, FakeWeb({}).client).run()

    assert links(session) == {}


def test_a_stopped_pass_leaves_links_pending_and_the_next_one_finishes(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    linking(make_document, make_feed(), POST)
    web = FakeWeb({POST: article_page(), FEED: atom()})
    stop = threading.Event()
    stop.set()
    service = LinkService(session, web.client)

    service.extract_pending()
    with pytest.raises(StoppedError):
        service.resolve_pending(stop)
    assert links(session)[POST] == (LinkStatus.PENDING, None)

    service.run()
    session.expire_all()
    assert links(session)[POST][0] is LinkStatus.ARTICLE


def test_an_unexpected_error_on_one_page_is_recorded_as_failed_and_the_rest_resolve(
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad = "https://bad.example.org/p"
    linking(make_document, make_feed(), POST, bad)
    web = FakeWeb({POST: article_page(), bad: b"<html>boom</html>", FEED: atom()})
    real = links_module.extract

    def flaky(page: bytes, url: str) -> object:
        if url == bad:
            raise RuntimeError("parser crashed")
        return real(page, url)

    monkeypatch.setattr(links_module, "extract", flaky)

    LinkService(session, web.client).run()

    session.expire_all()
    got = links(session)
    assert got[bad] == (LinkStatus.FAILED, None)
    assert got[POST][0] is LinkStatus.ARTICLE


def test_an_own_site_skip_points_at_the_post_once_another_blogs_link_stores_it(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    linking(make_document, make_feed(), POST, url="https://other.example.org/posts/0")
    linking(make_document, make_feed(), POST, url="https://third.example.net/p")
    web = FakeWeb({POST: article_page(), FEED: atom()})

    LinkService(session, web.client).run()

    doc = session.scalars(select(Document).where(Document.source == DocumentSource.LINK)).one()
    rows = session.scalars(select(DocumentLink)).all()
    assert {(r.status, r.target_document_id) for r in rows} == {(LinkStatus.ARTICLE, doc.id)}
    assert len(rows) == 2


def test_a_redirect_to_a_skipped_page_is_skipped_and_creates_nothing(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    short, gone = "https://bit.example.io/abc", "https://other.example.org/old-post"
    linking(make_document, make_feed(), short, gone)
    web = FakeWeb(
        {
            short: "https://github.com/a/b",
            "https://github.com/a/b": article_page(),
            gone: ROOT,
            ROOT: article_page(),
        }
    )

    LinkService(session, web.client).run()

    assert links(session) == {
        short: (LinkStatus.SKIPPED, None),
        gone: (LinkStatus.SKIPPED, None),
    }
    assert count(session, Feed) == 1


def test_a_failure_after_finding_the_feed_leaves_no_empty_candidate_feed(
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    linking(make_document, make_feed(), POST)
    web = FakeWeb({POST: article_page(), FEED: atom()})

    def broken(*_: object) -> None:
        raise RuntimeError("fill broke")

    monkeypatch.setattr(links_module, "fill", broken)

    LinkService(session, web.client).run()

    session.expire_all()
    assert links(session)[POST] == (LinkStatus.FAILED, None)
    assert session.scalars(select(Feed).where(Feed.status == FeedStatus.CANDIDATE)).all() == []


def test_a_write_error_on_one_url_doesnt_stop_the_other_hosts(
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    bad = "https://bad.example.net/p"
    linking(make_document, make_feed(), POST, bad)
    web = FakeWeb({POST: article_page(), FEED: atom()})
    real = DocumentLinkRepo.set_status

    def flaky(self: DocumentLinkRepo, url: str, *args: object) -> None:
        if url == bad:
            raise OperationalError("UPDATE", {}, Exception("database is locked"))
        real(self, url, *args)  # type: ignore[arg-type]

    monkeypatch.setattr(DocumentLinkRepo, "set_status", flaky)

    LinkService(session, web.client).run()

    session.expire_all()
    got = links(session)
    assert got[POST][0] is LinkStatus.ARTICLE
    assert got[bad] == (LinkStatus.PENDING, None)


def test_links_are_recorded_in_page_order(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    linking(make_document, make_feed(), "https://z.example.org/p", "https://a.example.org/p")

    LinkService(session, FakeWeb({}).client).extract_pending()

    rows = session.scalars(select(DocumentLink).order_by(DocumentLink.id)).all()
    assert [r.url for r in rows] == ["https://z.example.org/p", "https://a.example.org/p"]
