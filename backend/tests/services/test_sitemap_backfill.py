import threading
from collections.abc import Callable
from datetime import UTC, datetime

import httpx2 as httpx
import pytest
from conftest import FakeWeb
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.models import (
    Document,
    DocumentLink,
    DocumentSource,
    Feed,
    FeedStatus,
    LinkStatus,
)
from blog_aggregator.repos.link import DocumentLinkRepo
from blog_aggregator.services import ingestion
from blog_aggregator.services.ingestion import (
    BackfillFailedError,
    BackfillUnsupportedError,
    IngestionService,
)

SITE = "https://blog.example.com/"
HELD = SITE + "2024/01/05/held/"
NEW = SITE + "2024/02/01/new-post/"


def page(title: str = "A post", date: str | None = "2024-02-01", words: int = 200) -> bytes:
    body = " ".join(f"word{i}" for i in range(words))
    meta = f"<meta property='article:published_time' content='{date}'>" if date else ""
    return (
        f"<html><head><title>{title}</title>{meta}</head>"
        f"<body><article><h1>{title}</h1><p>{body}</p></article></body></html>"
    ).encode()


def urlset(*urls: str) -> bytes:
    locs = "".join(f"<url><loc>{u}</loc><lastmod>2026-12-14</lastmod></url>" for u in urls)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{locs}</urlset>'
    ).encode()


@pytest.fixture
def feed(make_feed: Callable[..., Feed], make_document: Callable[..., Document]) -> Feed:
    feed = make_feed(feed_url=SITE + "feed.xml", site_url=SITE)
    make_document(feed, url=HELD)
    make_document(feed, url=SITE + "posts/held-too/")  # a second post shape, without a date
    return feed


def backfill(session: Session, web: FakeWeb, feed: Feed) -> ingestion.BackfillResult:
    return IngestionService(session, web.client).backfill_by_id(feed.id)


def stored(session: Session) -> dict[str, Document]:
    docs = session.scalars(select(Document).where(Document.source == DocumentSource.SITEMAP))
    return {d.url: d for d in docs}


def test_stores_the_post_shaped_pages_the_sitemap_lists_from_the_cutoff_on(
    session: Session, feed: Feed
) -> None:
    pages: dict[str, bytes | str] = {
        SITE + "sitemap.xml": urlset(
            NEW,
            HELD,
            SITE + "tag/llm/",
            SITE + "about/",
            SITE + "2019/05/01/old/",
            SITE + "posts/short/",
            SITE + "posts/undated/",
            SITE + "posts/dated-earlier/",
            SITE + "posts/gone/",
        ),
        NEW: page("New post"),
        SITE + "tag/llm/": page(),
        SITE + "about/": page(),
        SITE + "2019/05/01/old/": page(date="2019-05-01"),
        SITE + "posts/short/": page(words=50),
        SITE + "posts/undated/": page(date=None),
        SITE + "posts/dated-earlier/": page(date="2021-01-01"),
    }
    web = FakeWeb(pages)

    result = backfill(session, web, feed)

    assert (result.new, result.updated) == (1, 0)
    doc = stored(session)[NEW]
    assert (doc.title, doc.published_at) == ("New post", datetime(2024, 2, 1, 12, tzinfo=UTC))
    assert doc.feed_id == feed.id
    assert doc.content_html and "word199" in doc.content_html
    fetched = set(web.requested)
    assert {HELD, SITE + "tag/llm/", SITE + "about/", SITE + "2019/05/01/old/"} & fetched == set()
    assert feed.backfill_state == {"pending": [], "done": True}


def test_robots_sitemaps_and_sitemap_indexes_are_followed(session: Session, feed: Feed) -> None:
    index = (
        '<?xml version="1.0"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
        f"<sitemap><loc>{SITE}posts.xml</loc></sitemap></sitemapindex>"
    ).encode()
    web = FakeWeb(
        {
            SITE + "robots.txt": f"User-agent: *\nSitemap: {SITE}index.xml\n".encode(),
            SITE + "index.xml": index,
            SITE + "posts.xml": urlset(NEW),
            NEW: page(),
        }
    )

    assert backfill(session, web, feed).new == 1
    assert SITE + "sitemap.xml" not in web.requested


def test_sitemap_xml_is_tried_when_the_robots_sitemaps_are_missing(
    session: Session, feed: Feed
) -> None:
    web = FakeWeb(
        {
            SITE + "robots.txt": f"Sitemap: {SITE}gone.xml\n".encode(),
            SITE + "sitemap.xml": urlset(NEW),
            NEW: page(),
        }
    )

    assert backfill(session, web, feed).new == 1


def test_a_robots_txt_that_fails_to_load_is_retried_next_time(session: Session, feed: Feed) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503 if request.url.path == "/robots.txt" else 404)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))

    with pytest.raises(BackfillFailedError):
        IngestionService(session, client).backfill_by_id(feed.id)
    assert feed.backfill_state == {}


def test_each_call_fetches_at_most_a_batch_and_the_next_resumes(
    session: Session, feed: Feed, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ingestion, "SITEMAP_BATCH", 2)
    urls = [SITE + f"2024/03/0{i}/p{i}/" for i in range(1, 6)]
    web = FakeWeb({SITE + "sitemap.xml": urlset(*urls), **dict.fromkeys(urls, page())})

    assert backfill(session, web, feed).new == 2
    assert feed.backfill_state == {"pending": urls[2:], "done": False}
    assert backfill(session, web, feed).new == 2
    assert backfill(session, web, feed).new == 1
    assert feed.backfill_state["done"] is True
    assert sorted(stored(session)) == sorted(urls)
    assert web.requested.count(SITE + "sitemap.xml") == 1


def test_a_page_that_fails_is_dropped_and_the_rest_continue(session: Session, feed: Feed) -> None:
    other = SITE + "2024/04/01/other/"
    web = FakeWeb({SITE + "sitemap.xml": urlset(SITE + "2024/03/01/gone/", other), other: page()})

    assert backfill(session, web, feed).new == 1
    assert feed.backfill_state["done"] is True


def test_a_page_whose_extraction_raises_is_dropped(
    session: Session, feed: Feed, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(page: bytes, url: str) -> None:
        raise ValueError("bad page")

    monkeypatch.setattr(ingestion, "extract", broken)
    web = FakeWeb({SITE + "sitemap.xml": urlset(NEW), NEW: page()})

    assert backfill(session, web, feed).new == 0
    assert feed.backfill_state == {"pending": [], "done": True}


def test_a_site_without_a_sitemap_is_marked_done_and_unsupported(
    session: Session, feed: Feed
) -> None:
    web = FakeWeb({SITE + "sitemap.xml": b"<html><body>Not found, but 200</body></html>"})

    with pytest.raises(BackfillUnsupportedError):
        backfill(session, web, feed)
    assert feed.backfill_state == {"done": True, "unsupported": True}
    requested = len(web.requested)
    with pytest.raises(BackfillUnsupportedError):
        backfill(session, web, feed)
    assert len(web.requested) == requested


def test_a_sitemap_that_fails_to_load_is_retried_next_time(session: Session, feed: Feed) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503 if request.url.path == "/sitemap.xml" else 404)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))

    with pytest.raises(BackfillFailedError):
        IngestionService(session, client).backfill_by_id(feed.id)
    assert feed.backfill_state == {}


def test_a_feed_with_no_posts_yet_is_left_for_later(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(site_url=SITE)
    web = FakeWeb({SITE + "sitemap.xml": urlset(NEW), NEW: page()})

    assert backfill(session, web, feed).new == 0
    assert (web.requested, feed.backfill_state) == ([], {})


def test_a_held_url_spelled_differently_is_not_fetched(
    session: Session, feed: Feed, make_document: Callable[..., Document]
) -> None:
    make_document(feed, url=SITE + "/2024/02/01/new-post/index.html", source=DocumentSource.LINK)
    web = FakeWeb({SITE + "sitemap.xml": urlset(NEW), NEW: page()})

    assert backfill(session, web, feed).new == 0
    assert NEW not in web.requested


def test_a_post_held_under_another_feed_is_not_fetched(
    session: Session,
    feed: Feed,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    other = SITE + "2024/03/01/other/"
    make_document(make_feed(status=FeedStatus.CANDIDATE), url=NEW, source=DocumentSource.LINK)
    make_document(make_feed(), url="https://www.blog.example.com/2024/03/01/other/")
    web = FakeWeb({SITE + "sitemap.xml": urlset(NEW, other), NEW: page(), other: page()})

    assert backfill(session, web, feed).new == 0
    assert {NEW, other} & set(web.requested) == set()


def test_a_page_that_redirects_to_another_site_is_not_stored(
    session: Session,
    feed: Feed,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    elsewhere = "https://other.example.org/p/cross-post"
    make_document(make_feed(status=FeedStatus.CANDIDATE), url=elsewhere, source=DocumentSource.LINK)
    web = FakeWeb({SITE + "sitemap.xml": urlset(NEW), NEW: elsewhere, elsewhere: page()})

    assert backfill(session, web, feed).new == 0
    assert session.scalar(select(func.count()).where(Document.url == elsewhere)) == 1


def test_a_post_whose_key_the_feed_already_uses_is_skipped_not_retried(
    session: Session, feed: Feed, make_document: Callable[..., Document]
) -> None:
    # e.g. FeedBurner: the entry's guid is the post URL, its link a redirect URL
    make_document(feed, url="https://feeds.example.com/~r/blog/1", dedupe_key=NEW.rstrip("/"))
    web = FakeWeb({SITE + "sitemap.xml": urlset(NEW), NEW: page()})

    assert backfill(session, web, feed).new == 0
    assert feed.backfill_state == {"pending": [], "done": True}


def test_a_later_refresh_entry_for_the_post_updates_it_instead_of_adding_one(
    session: Session, feed: Feed
) -> None:
    web = FakeWeb({SITE + "sitemap.xml": urlset(NEW), NEW: page()})
    backfill(session, web, feed)
    atom = (
        "<?xml version='1.0' encoding='utf-8'?><feed xmlns='http://www.w3.org/2005/Atom'>"
        f"<title>Blog</title><link rel='alternate' href='{SITE}'/>"
        "<entry><id>tag:blog,1</id><title>From the feed</title>"
        f"<link rel='alternate' href='{NEW}'/>"
        "<published>2024-02-01T00:00:00Z</published><updated>2024-02-02T00:00:00Z</updated>"
        "<content type='html'>&lt;p&gt;Feed body&lt;/p&gt;</content></entry></feed>"
    ).encode()
    web.pages[feed.feed_url] = atom

    IngestionService(session, web.client).refresh(feed)

    docs = session.scalars(select(Document).where(Document.url == NEW)).all()
    assert [d.title for d in docs] == ["From the feed"]


def test_unfinished_backfills_run_for_active_feeds_only(
    session: Session,
    feed: Feed,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    for status in (FeedStatus.CANDIDATE, FeedStatus.PAUSED):
        other = make_feed(site_url="https://other.example.org/", status=status)
        make_document(other, url="https://other.example.org/2024/01/01/x/")
    done = make_feed(site_url="https://done.example.org/", backfill_state={"done": True})
    make_document(done, url="https://done.example.org/2024/01/01/x/")
    session.commit()
    web = FakeWeb({SITE + "sitemap.xml": urlset(NEW), NEW: page()})

    IngestionService(session, web.client).backfill_unfinished(threading.Event())

    assert {u.split("/")[2] for u in web.requested} == {"blog.example.com"}
    assert list(stored(session)) == [NEW]


def test_a_link_to_a_backfilled_post_points_at_it(
    session: Session, feed: Feed, make_document: Callable[..., Document]
) -> None:
    citing = make_document()
    links = DocumentLinkRepo(session)
    links.add(
        DocumentLink(from_document_id=citing.id, url=NEW.rstrip("/"), status=LinkStatus.SKIPPED)
    )
    session.commit()

    backfill(session, FakeWeb({SITE + "sitemap.xml": urlset(NEW), NEW: page()}), feed)

    [target] = links.targets(citing.id, exclude_feed_status=FeedStatus.REMOVED)
    assert target.url == NEW


def links_to(*hrefs: str) -> bytes:
    return "".join(f'<a href="{h}">{h}</a>' for h in hrefs).encode()


def archived(session: Session) -> dict[str, Document]:
    docs = session.scalars(select(Document).where(Document.source == DocumentSource.ARCHIVE))
    return {d.url: d for d in docs}


POST = SITE + "2024/02/01/new-post"
DIRECT = SITE + "2023/03/09/direct"


def test_a_site_without_a_sitemap_backfills_from_its_archive(
    session: Session, feed: Feed, make_document: Callable[..., Document]
) -> None:
    citing = make_document()
    links = DocumentLinkRepo(session)
    links.add(DocumentLink(from_document_id=citing.id, url=POST, status=LinkStatus.SKIPPED))
    session.commit()
    web = FakeWeb(
        {
            SITE: links_to("/about", "/archive/"),
            SITE + "archive": links_to("/2024/", "/2019/", "/about", DIRECT),
            SITE + "2024": links_to(POST, HELD),
            SITE + "about": page(),
            POST: page("New post"),
            DIRECT: page("Direct", date="2023-03-09"),
        }
    )

    assert backfill(session, web, feed).new == 2

    doc = archived(session)[POST]
    assert (doc.title, doc.published_at) == ("New post", datetime(2024, 2, 1, 12, tzinfo=UTC))
    assert DIRECT in archived(session)
    assert {SITE + "2019", HELD, HELD.rstrip("/"), SITE + "archive/"} & set(web.requested) == set()
    assert feed.backfill_state["done"] is True
    [target] = links.targets(citing.id, exclude_feed_status=FeedStatus.REMOVED)
    assert target.url == POST


def test_the_fixed_archive_paths_are_tried_after_the_home_link(
    session: Session, feed: Feed
) -> None:
    web = FakeWeb(
        {
            SITE: links_to("/old-archive/"),
            SITE + "archives/": links_to(POST),
            POST: page(),
        }
    )

    assert backfill(session, web, feed).new == 1
    assert web.requested.index(SITE + "old-archive") < web.requested.index(SITE + "archive/")


def test_a_sitemap_without_posts_falls_back_to_the_archive(session: Session, feed: Feed) -> None:
    web = FakeWeb(
        {
            SITE + "sitemap.xml": urlset(SITE + "about/", SITE + "tag/x/"),
            SITE + "archive/": links_to(POST),
            POST: page(),
        }
    )

    assert backfill(session, web, feed).new == 1
    assert list(archived(session)) == [POST]


def test_a_sitemap_with_posts_is_used_alone(session: Session, feed: Feed) -> None:
    web = FakeWeb({SITE + "sitemap.xml": urlset(NEW), NEW: page()})

    backfill(session, web, feed)

    assert SITE + "archive/" not in web.requested
    assert SITE not in web.requested


def test_an_archive_page_that_fails_to_load_is_retried_next_time(
    session: Session, feed: Feed
) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503 if request.url.path == "/archive/" else 404)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))

    with pytest.raises(BackfillFailedError):
        IngestionService(session, client).backfill_by_id(feed.id)
    assert feed.backfill_state == {}


def test_an_index_page_that_is_gone_is_skipped(session: Session, feed: Feed) -> None:
    web = FakeWeb(
        {
            SITE + "archive/": links_to("/2023/", "/2024/"),
            SITE + "2024": links_to(POST),
            POST: page(),
        }
    )

    assert backfill(session, web, feed).new == 1


def test_a_failing_home_or_index_page_is_skipped_and_the_rest_still_list(
    session: Session, feed: Feed
) -> None:
    pages = {
        "/archive/": links_to("/2023/", "/2024/"),
        "/2024": links_to(POST),
        POST.removeprefix(SITE.rstrip("/")): page(),
    }

    def handle(request: httpx.Request) -> httpx.Response:
        if request.url.path in {"/", "/2023"}:
            return httpx.Response(403 if request.url.path == "/" else 500)
        body = pages.get(request.url.path)
        return httpx.Response(200, content=body) if body is not None else httpx.Response(404)

    client = FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))

    assert IngestionService(session, client).backfill_by_id(feed.id).new == 1


def test_an_archive_path_that_redirects_home_is_not_the_archive(
    session: Session, feed: Feed
) -> None:
    web = FakeWeb(
        {
            SITE: links_to(POST),
            SITE + "archive/": SITE,
            SITE + "archives/": links_to(DIRECT),
            DIRECT: page(date="2023-03-09"),
        }
    )

    backfill(session, web, feed)

    assert list(archived(session)) == [DIRECT]


def test_a_home_link_shaped_like_a_post_is_not_an_archive_candidate(
    session: Session, feed: Feed
) -> None:
    web = FakeWeb({SITE: links_to("/2024/01/09/archive-of-my-thoughts")})

    with pytest.raises(BackfillUnsupportedError):
        backfill(session, web, feed)
    assert SITE + "2024/01/09/archive-of-my-thoughts" not in web.requested


def test_one_listing_fetches_at_most_max_sitemaps_archive_pages(
    session: Session, feed: Feed, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(ingestion, "MAX_SITEMAPS", 3)
    web = FakeWeb(
        {
            SITE + "archive/": links_to("/a", "/b", "/c", "/d"),
            SITE + "archives/": links_to("/e", "/f"),
        }
    )

    with pytest.raises(BackfillUnsupportedError):
        backfill(session, web, feed)
    assert (
        len([u for u in web.requested if u.startswith(SITE + "archive")])
        + len(
            [u for u in web.requested if u.rstrip("/")[-2:] in {"/a", "/b", "/c", "/d", "/e", "/f"}]
        )
        == 3
    )


def test_a_refresh_adopts_an_archive_post_whose_feed_guid_isnt_its_url(
    session: Session, feed: Feed, make_document: Callable[..., Document]
) -> None:
    make_document(feed, source=DocumentSource.ARCHIVE, url=POST, dedupe_key=POST)
    session.commit()
    atom = (
        "<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'><title>Blog</title>"
        f"<entry><id>tag:blog,1</id><title>Post</title><link rel='alternate' href='{POST}'/>"
        "<content type='html'>&lt;p&gt;Body&lt;/p&gt;</content></entry></feed>"
    )
    web = FakeWeb({SITE + "feed.xml": atom.encode()})

    IngestionService(session, web.client).refresh_by_id(feed.id)

    assert len(session.scalars(select(Document).where(Document.url == POST)).all()) == 1
