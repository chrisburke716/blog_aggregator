from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx2 as httpx
import pytest
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.models import (
    ContentStatus,
    Document,
    DocumentSource,
    Feed,
    FeedStatus,
    Triage,
)
from blog_aggregator.services import ingestion
from blog_aggregator.services.ingestion import (
    BackfillFailedError,
    BackfillUnsupportedError,
    FeedNotFoundError,
    FeedRemovedError,
    IngestionService,
    RefreshResult,
    RefreshStatus,
)

FEEDS = Path(__file__).parent.parent / "fixtures" / "feeds"
MURAT = (FEEDS / "murat_atom.xml").read_bytes()
HAMEL = (FEEDS / "hamel_style_rss.xml").read_bytes()
HAMEL_DESC = (FEEDS / "hamel_description_rss.xml").read_bytes()
JUDGES_PAGE = (FEEDS.parent / "pages" / "hamel_judges.html").read_bytes()
FEED_URL = "https://hamel.example.com/index.xml"
JUDGES_URL = "https://hamel.example.com/blog/posts/judges/"
HOME_URL = "https://hamel.example.com/"
HOME_PAGE = (FEEDS.parent / "pages" / "hamel_home.html").read_bytes()
RAG_URL = "https://hamel.example.com/notes/llm/rag/not_dead.html"

Handler = Callable[[httpx.Request], httpx.Response]


def serve(body: bytes, headers: dict[str, str] | None = None) -> Handler:
    return lambda _: httpx.Response(200, content=body, headers=headers or {})


def route(pages: dict[str, bytes], seen: list[str] | None = None) -> Handler:
    """Serves each URL's body, 404 for any other URL; records requested URLs in `seen`."""

    def handle(request: httpx.Request) -> httpx.Response:
        if seen is not None:
            seen.append(str(request.url))
        body = pages.get(str(request.url))
        return httpx.Response(200, content=body) if body is not None else httpx.Response(404)

    return handle


def service(session: Session, handler: Handler) -> IngestionService:
    return IngestionService(
        session, FeedClient(httpx.Client(transport=httpx.MockTransport(handler)))
    )


def doc_count(session: Session) -> int:
    return session.scalar(select(func.count()).select_from(Document)) or 0


def test_first_refresh_stores_every_entry_with_content(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    result = service(session, serve(MURAT)).refresh(feed)

    assert (result.status, result.new, result.updated) == (RefreshStatus.OK, 3, 0)
    docs = list(session.scalars(select(Document).order_by(Document.published_at)))
    assert len(docs) == 3
    assert {d.source for d in docs} == {DocumentSource.FEED}
    assert {d.content_status for d in docs} == {ContentStatus.FULL}
    assert all(d.content_html and d.content_text and d.word_count for d in docs)
    assert docs[-1].title == "Best of metadata in 2026"


def test_second_refresh_creates_no_duplicates(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    svc = service(session, serve(MURAT))
    svc.refresh(feed)
    result = svc.refresh(feed)

    assert (result.new, result.updated) == (0, 0)
    assert doc_count(session) == 3


def test_an_entry_repeated_within_one_feed_is_stored_once(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    item = (
        b"<item><title>Post</title><link>https://dup.example.com/post</link>"
        b"<guid>post-1</guid><description>Body</description></item>"
    )
    rss = b'<rss version="2.0"><channel><title>Dup</title>' + item * 2 + b"</channel></rss>"
    result = service(session, serve(rss)).refresh(make_feed())

    assert (result.status, result.new) == (RefreshStatus.OK, 1)
    assert doc_count(session) == 1


def test_link_out_stubs_sharing_the_site_url_are_kept_apart_and_not_duplicated(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    svc = service(session, serve(HAMEL))
    svc.refresh(feed)
    svc.refresh(feed)

    statuses = sorted(d.content_status for d in session.scalars(select(Document)))
    assert statuses == [ContentStatus.FULL, ContentStatus.STUB, ContentStatus.STUB]


def test_feed_with_whole_posts_in_descriptions_stores_them_full(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    service(session, serve(HAMEL_DESC)).refresh(make_feed())

    docs = {d.title: d for d in session.scalars(select(Document))}
    assert len(docs) == 5
    full = {t for t, d in docs.items() if d.content_status is ContentStatus.FULL}
    assert full == {"A Field Guide to Evals", "Why Benchmarks Mislead"}
    guide = docs["A Field Guide to Evals"]
    assert guide.content_html is not None and "<pre>" in guide.content_html
    assert guide.word_count is not None and guide.word_count > 150
    assert docs["Stop Saying RAG Is Dead"].content_status is ContentStatus.STUB


def test_stub_stored_before_now_becomes_full_on_the_next_refresh(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    feed = make_feed()
    url = "https://hamel.example.com/blog/posts/field-guide/"
    stub = make_document(feed, dedupe_key=url, url=url, content_status=ContentStatus.STUB)

    result = service(session, serve(HAMEL_DESC)).refresh(feed)

    assert result.updated == 1
    assert stub.content_status is ContentStatus.FULL
    assert stub.content_text is not None and stub.word_count is not None
    assert doc_count(session) == 5


def test_site_url_stubs_are_not_reprocessed_on_every_refresh(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    svc = service(session, serve(HAMEL_DESC))
    svc.refresh(feed)
    result = svc.refresh(feed)

    assert (result.new, result.updated) == (0, 0)


def test_teaser_with_an_article_url_is_extracted_from_the_page(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(feed_url=FEED_URL)
    service(session, route({FEED_URL: HAMEL_DESC, JUDGES_URL: JUDGES_PAGE})).refresh(feed)

    doc = session.scalars(select(Document).where(Document.url == JUDGES_URL)).one()
    assert doc.content_status is ContentStatus.EXTRACTED
    assert doc.content_text is not None and "held-out set" in doc.content_text
    assert "About Hamel" not in doc.content_text
    assert doc.excerpt == "A short teaser for a post that lives on the site."


def test_article_page_that_fails_leaves_the_document_failed_and_the_refresh_ok(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(feed_url=FEED_URL)
    result = service(session, route({FEED_URL: HAMEL_DESC})).refresh(feed)

    assert result.status is RefreshStatus.OK
    doc = session.scalars(select(Document).where(Document.url == JUDGES_URL)).one()
    assert doc.content_status is ContentStatus.FAILED
    assert doc.excerpt == "A short teaser for a post that lives on the site."
    assert doc.content_html is None


def test_site_url_is_fetched_once_per_refresh_and_extracted_pages_not_again(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(feed_url=FEED_URL)
    seen: list[str] = []
    svc = service(session, route({FEED_URL: HAMEL_DESC, JUDGES_URL: JUDGES_PAGE}, seen))
    svc.refresh(feed)
    svc.refresh(feed)

    # The two site-URL stubs share one homepage fetch (a 404 here); they stay stubs, so the next
    # refresh looks again.
    assert seen == [FEED_URL, HOME_URL, JUDGES_URL, FEED_URL, HOME_URL]


def test_site_url_stub_gets_its_article_url_from_the_homepage(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(feed_url=FEED_URL)
    pages = {FEED_URL: HAMEL_DESC, HOME_URL: HOME_PAGE, RAG_URL: JUDGES_PAGE}
    result = service(session, route(pages)).refresh(feed)

    assert result.status is RefreshStatus.OK
    docs = {d.title: d for d in session.scalars(select(Document))}
    rag = docs["Stop Saying RAG Is Dead"]
    assert (rag.url, rag.content_status) == (RAG_URL, ContentStatus.EXTRACTED)
    assert (
        rag.excerpt == "Why the future of RAG lies in better retrieval, not bigger context windows."
    )
    inspect = docs["Inspect AI, An OSS Python Library"]
    assert (inspect.url, inspect.content_status) == (HOME_URL, ContentStatus.STUB)


def test_homepage_that_fails_leaves_site_url_stubs_as_stubs(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(feed_url=FEED_URL)
    result = service(session, route({FEED_URL: HAMEL_DESC})).refresh(feed)

    assert result.status is RefreshStatus.OK
    rag = session.scalars(select(Document).where(Document.title == "Stop Saying RAG Is Dead")).one()
    assert (rag.url, rag.content_status) == (HOME_URL, ContentStatus.STUB)


def test_feed_without_site_url_stubs_never_fetches_the_homepage(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    seen: list[str] = []
    service(session, route({FEED_URL: MURAT}, seen)).refresh(make_feed(feed_url=FEED_URL))

    assert seen == [FEED_URL]


def test_stored_site_url_stub_is_upgraded_once_the_homepage_links_it(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(feed_url=FEED_URL)
    service(session, route({FEED_URL: HAMEL_DESC})).refresh(feed)
    pages = {FEED_URL: HAMEL_DESC, HOME_URL: HOME_PAGE, RAG_URL: JUDGES_PAGE}
    result = service(session, route(pages)).refresh(feed)

    assert result.updated == 1
    assert doc_count(session) == 5
    rag = session.scalars(select(Document).where(Document.title == "Stop Saying RAG Is Dead")).one()
    assert (rag.url, rag.content_status) == (RAG_URL, ContentStatus.EXTRACTED)


def test_refresh_detects_blogger_feeds_from_the_generator(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    murat, hamel = make_feed(), make_feed()
    service(session, serve(MURAT)).refresh(murat)
    service(session, serve(HAMEL)).refresh(hamel)

    assert (murat.adapter, hamel.adapter) == ("blogger", "generic")


def test_entry_with_newer_updated_date_is_updated_in_place(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    service(session, serve(MURAT)).refresh(feed)
    edited = MURAT.replace(
        b"2026-12-09T11:28:18.670-05:00", b"2026-12-10T09:00:00.000-05:00", 1
    ).replace(b"Best of metadata in 2026", b"Best of metadata in 2026 (edited)", 1)
    result = service(session, serve(edited)).refresh(feed)

    assert (result.new, result.updated) == (0, 1)
    titles = {d.title for d in session.scalars(select(Document))}
    assert "Best of metadata in 2026 (edited)" in titles
    assert doc_count(session) == 3


def test_ingested_documents_start_untriaged(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    service(session, serve(MURAT)).refresh(make_feed())

    assert {d.triage for d in session.scalars(select(Document))} == {Triage.NEW}
    assert all(type(d.triage) is Triage for d in session.scalars(select(Document)))


def test_updating_an_edited_entry_keeps_its_article_state(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    service(session, serve(MURAT)).refresh(feed)
    when = datetime(2026, 12, 20, tzinfo=UTC)
    for doc in session.scalars(select(Document)):
        doc.triage, doc.triaged_at, doc.done_at, doc.opened_at = Triage.SAVED, when, when, when
    session.commit()
    edited = MURAT.replace(
        b"2026-12-09T11:28:18.670-05:00", b"2026-12-10T09:00:00.000-05:00", 1
    ).replace(b"Best of metadata in 2026", b"Best of metadata in 2026 (edited)", 1)

    assert service(session, serve(edited)).refresh(feed).updated == 1
    states = {
        (d.triage, d.triaged_at, d.done_at, d.opened_at) for d in session.scalars(select(Document))
    }
    assert states == {(Triage.SAVED, when, when, when)}


def test_caching_headers_saved_and_304_stores_nothing(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    service(session, serve(MURAT, {"ETag": '"v1"', "Last-Modified": "Thu, 17 Dec 2026"})).refresh(
        feed
    )
    assert (feed.etag, feed.last_modified) == ('"v1"', "Thu, 17 Dec 2026")
    first_fetch = feed.last_fetched_at

    seen: dict[str, str | None] = {}

    def not_modified(request: httpx.Request) -> httpx.Response:
        seen["etag"] = request.headers.get("If-None-Match")
        return httpx.Response(304)

    result = service(session, not_modified).refresh(feed)
    assert result.status is RefreshStatus.NOT_MODIFIED
    assert seen["etag"] == '"v1"'
    assert doc_count(session) == 3
    assert feed.last_fetched_at is not None and first_fetch is not None
    assert feed.last_fetched_at >= first_fetch
    assert feed.last_fetch_status == "not_modified"


@pytest.mark.parametrize(
    "handler",
    [lambda _: httpx.Response(500), serve(b"<html>not a feed</html>")],
    ids=["fetch-error", "parse-error"],
)
def test_failure_is_recorded_and_committed_and_existing_documents_kept(
    session: Session, engine: Engine, make_feed: Callable[..., Feed], handler: Handler
) -> None:
    feed = make_feed()
    service(session, serve(MURAT)).refresh(feed)
    result = service(session, handler).refresh(feed)

    assert result.status is RefreshStatus.ERROR
    assert result.error
    with Session(engine) as fresh:
        stored = fresh.get(Feed, feed.id)
        assert stored is not None
        assert stored.last_fetch_status == "error"
        assert stored.last_fetch_error == result.error
        assert stored.last_fetched_at is not None
        assert fresh.scalar(select(func.count()).select_from(Document)) == 3


def test_success_clears_previous_error(session: Session, make_feed: Callable[..., Feed]) -> None:
    feed = make_feed(last_fetch_status="error", last_fetch_error="boom")
    service(session, serve(MURAT)).refresh(feed)
    assert (feed.last_fetch_status, feed.last_fetch_error) == ("ok", None)


def test_feed_title_and_site_url_filled_only_when_empty(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    blank = make_feed()
    named = make_feed(title="My name for it")
    svc = service(session, serve(MURAT))
    svc.refresh(blank)
    svc.refresh(named)

    assert (blank.title, blank.site_url) == ("Metadata", "https://muratbuffalo.blogspot.com/")
    assert named.title == "My name for it"


def test_refresh_by_id_rejects_unknown_and_removed_feeds(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    removed = make_feed(status=FeedStatus.REMOVED)
    svc = service(session, serve(MURAT))
    with pytest.raises(FeedNotFoundError):
        svc.refresh_by_id(9999)
    with pytest.raises(FeedRemovedError):
        svc.refresh_by_id(removed.id)


@pytest.mark.parametrize("status", [FeedStatus.ACTIVE, FeedStatus.PAUSED, FeedStatus.CANDIDATE])
def test_refresh_by_id_refreshes_non_removed_feeds(
    session: Session, make_feed: Callable[..., Feed], status: FeedStatus
) -> None:
    feed = make_feed(status=status)
    assert service(session, serve(MURAT)).refresh_by_id(feed.id).new == 3


def test_refresh_stale_skips_fresh_feeds_and_continues_past_failures(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    now = datetime.now(UTC)
    broken = make_feed(feed_url="https://broken.example.com/feed")
    good = make_feed(feed_url="https://good.example.com/feed")
    fresh = make_feed(feed_url="https://fresh.example.com/feed", last_fetched_at=now)
    session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "broken.example.com":
            raise httpx.ConnectError("refused", request=request)
        return httpx.Response(200, content=MURAT)

    service(session, handler).refresh_stale(max_age=timedelta(minutes=60))
    session.expire_all()  # refreshed in the pool's own sessions

    assert broken.last_fetch_status == "error"
    assert good.last_fetch_status == "ok"
    assert fresh.last_fetch_status is None
    assert doc_count(session) == 3


def test_refresh_uses_the_feeds_current_caching_headers(
    session: Session, engine: Engine, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(etag='"v1"')
    session.commit()
    with Session(engine) as other:  # e.g. a manual refresh while the startup thread holds `feed`
        stored = other.get(Feed, feed.id)
        assert stored is not None
        stored.etag = '"v2"'
        other.commit()
    seen: dict[str, str | None] = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["etag"] = request.headers.get("If-None-Match")
        return httpx.Response(304)

    service(session, handler).refresh(feed)
    assert seen["etag"] == '"v2"'


def test_raw_html_is_stored_as_received_and_display_html_sanitized(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    service(session, serve(HAMEL)).refresh(make_feed())
    full = select(Document).where(Document.content_status == ContentStatus.FULL)
    doc = session.scalars(full).one()
    assert doc.content_raw_html is not None and "<script>" in doc.content_raw_html
    assert doc.content_html is not None and "<script" not in doc.content_html


def test_refresh_all_refreshes_active_feeds_only_and_reports_each(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    broken = make_feed(feed_url="https://broken.example.com/feed")
    good = make_feed(feed_url="https://good.example.com/feed")
    paused = make_feed(status=FeedStatus.PAUSED)
    removed = make_feed(status=FeedStatus.REMOVED)
    session.commit()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "broken.example.com":
            raise httpx.ConnectError("refused", request=request)
        return httpx.Response(200, content=MURAT)

    results = service(session, handler).refresh_all()

    assert [(r.feed_id, r.status, r.new) for r in results] == [
        (broken.id, RefreshStatus.ERROR, 0),
        (good.id, RefreshStatus.OK, 3),
    ]
    assert paused.last_fetched_at is None and removed.last_fetched_at is None


def test_refresh_all_reports_an_unexpected_failure_and_continues(
    session: Session, make_feed: Callable[..., Feed], monkeypatch: pytest.MonkeyPatch
) -> None:
    first = make_feed(title="First")
    second = make_feed()
    session.commit()
    real_refresh = IngestionService._refresh

    def _refresh(self: IngestionService, feed: Feed) -> RefreshResult:
        if feed.id == first.id:
            raise RuntimeError("boom")
        return real_refresh(self, feed)

    monkeypatch.setattr(IngestionService, "_refresh", _refresh)
    results = service(session, serve(MURAT)).refresh_all()

    assert [(r.feed_id, r.status, r.error, r.feed.title) for r in results] == [
        (first.id, RefreshStatus.ERROR, "unexpected error", "First"),
        (second.id, RefreshStatus.OK, None, "Metadata"),
    ]


def test_an_unexpected_failure_is_recorded_so_the_feed_waits_for_the_next_interval(
    session: Session, make_feed: Callable[..., Feed], monkeypatch: pytest.MonkeyPatch
) -> None:
    feed = make_feed()
    session.commit()

    def explode(_: bytes) -> object:
        raise RuntimeError("boom")

    monkeypatch.setattr(ingestion, "parse", explode)
    result = service(session, serve(MURAT)).refresh(feed)

    assert result.status is RefreshStatus.ERROR
    assert (feed.last_fetch_status, feed.last_fetch_error) == ("error", "unexpected error")
    assert feed.last_fetched_at is not None
    assert doc_count(session) == 0


def test_refresh_all_with_no_active_feeds_returns_nothing(session: Session) -> None:
    assert service(session, serve(MURAT)).refresh_all() == []


def test_backfill_stores_every_page_and_marks_the_feed_done(
    session: Session, make_feed: Callable[..., Feed], blogger_archive: Callable[..., Handler]
) -> None:
    feed = make_feed(adapter="blogger")
    seen: list[int] = []
    result = service(session, blogger_archive(320, seen=seen)).backfill_by_id(feed.id)

    assert (result.new, result.updated) == (320, 0)
    assert doc_count(session) == 320
    assert seen == [1, 151, 301, 321]
    assert feed.backfill_state == {"next_start": 321, "done": True}


def test_backfill_failure_keeps_earlier_pages_and_resumes_where_it_stopped(
    session: Session, make_feed: Callable[..., Feed], blogger_archive: Callable[..., Handler]
) -> None:
    feed = make_feed(adapter="blogger")
    with pytest.raises(BackfillFailedError, match="HTTP 503"):
        service(session, blogger_archive(320, fail_at={151})).backfill_by_id(feed.id)
    session.rollback()

    assert doc_count(session) == 150
    assert feed.backfill_state == {"next_start": 151, "done": False}
    seen: list[int] = []
    result = service(session, blogger_archive(320, seen=seen)).backfill_by_id(feed.id)
    assert seen[0] == 151
    assert (result.new, doc_count(session)) == (170, 320)


def test_backfill_overlapping_the_latest_entries_adds_no_duplicates(
    session: Session, make_feed: Callable[..., Feed], blogger_archive: Callable[..., Handler]
) -> None:
    feed = make_feed(adapter="blogger")
    svc = service(session, blogger_archive(30))
    svc.refresh(feed)
    result = svc.backfill_by_id(feed.id)

    assert (result.new, doc_count(session)) == (5, 30)


def test_backfill_stops_when_the_server_ignores_paging(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(adapter="blogger")
    result = service(session, serve(MURAT)).backfill_by_id(feed.id)  # same page for any start-index

    assert result.new == 3
    assert feed.backfill_state["done"] is True


def test_backfill_of_a_done_feed_fetches_nothing(
    session: Session, make_feed: Callable[..., Feed], blogger_archive: Callable[..., Handler]
) -> None:
    feed = make_feed(adapter="blogger", backfill_state={"next_start": 321, "done": True})
    seen: list[int] = []
    result = service(session, blogger_archive(320, seen=seen)).backfill_by_id(feed.id)

    assert (result.new, seen) == (0, [])


def test_backfill_is_refused_for_unknown_removed_and_non_blogger_feeds(
    session: Session, make_feed: Callable[..., Feed], blogger_archive: Callable[..., Handler]
) -> None:
    svc = service(session, blogger_archive(10))
    with pytest.raises(FeedNotFoundError):
        svc.backfill_by_id(9999)
    with pytest.raises(FeedRemovedError):
        svc.backfill_by_id(make_feed(adapter="blogger", status=FeedStatus.REMOVED).id)
    with pytest.raises(BackfillUnsupportedError):
        svc.backfill_by_id(make_feed().id)


def test_extraction_that_raises_leaves_the_document_failed_and_the_refresh_ok(
    session: Session, make_feed: Callable[..., Feed], monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(page: bytes, url: str) -> None:
        raise ValueError("bad page")

    monkeypatch.setattr("blog_aggregator.services.ingestion.extract", broken)
    feed = make_feed(feed_url=FEED_URL)
    result = service(session, route({FEED_URL: HAMEL_DESC, JUDGES_URL: JUDGES_PAGE})).refresh(feed)

    assert result.status is RefreshStatus.OK
    doc = session.scalars(select(Document).where(Document.url == JUDGES_URL)).one()
    assert doc.content_status is ContentStatus.FAILED


def test_edited_site_url_entry_keeps_the_article_url_it_resolved(
    session: Session, make_feed: Callable[..., Feed]
) -> None:
    def atom(updated: str) -> bytes:
        return f"""<?xml version="1.0" encoding="utf-8"?>
<feed xmlns="http://www.w3.org/2005/Atom"><title>H</title>
<link rel="alternate" href="{HOME_URL}"/>
<entry><title>Stop Saying RAG Is Dead</title><id>{HOME_URL}</id>
<link rel="alternate" href="{HOME_URL}"/><updated>{updated}</updated>
<summary>Why the future of RAG lies in better retrieval.</summary></entry></feed>""".encode()

    feed = make_feed(feed_url=FEED_URL)
    pages = {HOME_URL: HOME_PAGE, RAG_URL: JUDGES_PAGE}
    service(session, route({**pages, FEED_URL: atom("2026-01-01T00:00:00Z")})).refresh(feed)
    service(session, route({**pages, FEED_URL: atom("2026-02-01T00:00:00Z")})).refresh(feed)
    doc = session.scalars(select(Document)).one()
    assert (doc.url, doc.content_status) == (RAG_URL, ContentStatus.EXTRACTED)

    # The homepage no longer answers: the stored article URL is reused, not lost.
    no_home = {RAG_URL: JUDGES_PAGE, FEED_URL: atom("2026-03-01T00:00:00Z")}
    service(session, route(no_home)).refresh(feed)
    assert (doc.url, doc.content_status) == (RAG_URL, ContentStatus.EXTRACTED)


def test_following_a_candidate_updates_its_linked_article_instead_of_duplicating_it(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    feed = make_feed(
        feed_url="https://cand.example.com/feed.xml",
        site_url="https://cand.example.com/",
        status=FeedStatus.CANDIDATE,
    )
    linked = make_document(
        feed,
        source=DocumentSource.LINK,
        url="https://cand.example.com/posts/1",
        dedupe_key="https://cand.example.com/posts/1",
        triage=Triage.SAVED,
        triaged_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    atom = (
        b"<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'><title>C</title>"
        b"<link rel='alternate' href='https://cand.example.com/'/>"
        b"<entry><id>tag:cand,1</id><title>Post one</title>"
        b"<link rel='alternate' href='https://cand.example.com/posts/1/'/>"
        b"<updated>2026-01-01T00:00:00Z</updated>"
        b"<content type='html'>&lt;p&gt;Body&lt;/p&gt;</content>"
        b"</entry></feed>"
    )
    feed.status = FeedStatus.ACTIVE

    result = service(session, serve(atom)).refresh(feed)

    assert (result.new, result.updated) == (0, 1)
    assert doc_count(session) == 1
    session.refresh(linked)
    assert linked.dedupe_key == "tag:cand,1"
    assert linked.title == "Post one"
    assert linked.source is DocumentSource.LINK
    assert linked.triage is Triage.SAVED


def test_the_url_fallback_never_merges_two_feed_entries(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    feed = make_feed(feed_url="https://f.example.com/feed.xml", site_url="https://f.example.com/")
    make_document(feed, url="https://f.example.com/p", dedupe_key="tag:old")
    atom = (
        b"<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'><title>F</title>"
        b"<entry><id>tag:new</id><title>Same URL</title>"
        b"<link rel='alternate' href='https://f.example.com/p'/>"
        b"<updated>2026-01-01T00:00:00Z</updated><content type='html'>x</content></entry></feed>"
    )

    assert service(session, serve(atom)).refresh(feed).new == 1
