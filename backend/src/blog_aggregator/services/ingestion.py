import logging
import threading
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import timedelta
from enum import StrEnum
from functools import partial
from urllib.parse import urljoin

from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient, FeedFetchError
from blog_aggregator.ingestion.adapters import blogger
from blog_aggregator.ingestion.adapters.generic import parse
from blog_aggregator.ingestion.archive import archive_pages, index_pages
from blog_aggregator.ingestion.content import ProcessedContent, process
from blog_aggregator.ingestion.dedupe import dedupe_key, normalize_url
from blog_aggregator.ingestion.discovery import title_links
from blog_aggregator.ingestion.extract import ARTICLE_MIN_WORDS, extract, page_meta
from blog_aggregator.ingestion.links import page_links
from blog_aggregator.ingestion.sitemap import (
    dated_before,
    host,
    page_key,
    parse_sitemap,
    path_shape,
    robots_sitemaps,
)
from blog_aggregator.ingestion.types import EntryData, FeedParseError
from blog_aggregator.models import ContentStatus, Document, DocumentSource, Feed, FeedStatus
from blog_aggregator.models.base import utcnow
from blog_aggregator.repos.document import DocumentRepo
from blog_aggregator.repos.feed import FeedRepo
from blog_aggregator.repos.link import DocumentLinkRepo
from blog_aggregator.services.parallel import map_in_sessions
from blog_aggregator.services.scoring import CUTOFF

log = logging.getLogger(__name__)

# Two refreshes of one feed would race on the (feed_id, dedupe_key) insert.
feed_locks: defaultdict[int, threading.Lock] = defaultdict(threading.Lock)

# Page fetches per feed per call: keeps a poll tick short, so a big archive loads over many ticks.
SITEMAP_BATCH = 50
# Child sitemaps followed from an index, or index pages from an archive page, against a runaway one.
MAX_SITEMAPS = 100


class FeedNotFoundError(Exception):
    pass


class FeedRemovedError(Exception):
    pass


class BackfillUnsupportedError(Exception):
    pass


class BackfillFailedError(Exception):
    pass


class RefreshStatus(StrEnum):
    OK = "ok"
    NOT_MODIFIED = "not_modified"
    ERROR = "error"


@dataclass(frozen=True)
class RefreshResult:
    feed: Feed
    status: RefreshStatus
    new: int = 0
    updated: int = 0
    error: str | None = None

    @property
    def feed_id(self) -> int:
        return self.feed.id


@dataclass(frozen=True)
class BackfillResult:
    feed: Feed
    new: int
    updated: int

    @property
    def feed_id(self) -> int:
        return self.feed.id


class IngestionService:
    def __init__(self, session: Session, client: FeedClient) -> None:
        self._session = session
        self._client = client
        self._feeds = FeedRepo(session)
        self._links = DocumentLinkRepo(session)
        self._documents = DocumentRepo(session)

    def refresh_by_id(self, feed_id: int) -> RefreshResult:
        return self.refresh(self._get_not_removed(feed_id))

    def backfill_by_id(self, feed_id: int, stop: threading.Event | None = None) -> BackfillResult:
        """Loads the feed's older posts: a Blogger feed's pages to the end, any other feed's next
        SITEMAP_BATCH sitemap posts.

        Raises BackfillUnsupportedError for a site with no sitemap or archive, BackfillFailedError
        for a failed Blogger page, sitemap or archive page; what was stored stays and the next call
        resumes.
        """
        feed = self._get_not_removed(feed_id)
        if feed.adapter == blogger.NAME:
            return self._backfill_blogger(feed, stop)
        return self._backfill_sitemap(feed, stop)

    def _backfill_blogger(self, feed: Feed, stop: threading.Event | None) -> BackfillResult:
        """Fetches the feed's older pages until the end, committing after each page. Stops early
        when `stop` is set or the feed is removed."""
        new = updated = 0
        with self._session.no_autoflush:
            while not (stop is not None and stop.is_set()):
                self._session.refresh(feed)
                if feed.status is FeedStatus.REMOVED or feed.backfill_state.get("done"):
                    break
                start = feed.backfill_state.get("next_start", 1)
                # Fetched outside the feed lock, so a refresh of this feed waits for one store,
                # not for a whole multi-page backfill.
                try:
                    fetched = self._client.fetch(blogger.page_url(feed.feed_url, start))
                    assert fetched.content is not None
                    entries = parse(fetched.content).entries
                except (FeedFetchError, FeedParseError) as exc:
                    raise BackfillFailedError(str(exc) or type(exc).__name__) from exc
                with feed_locks[feed.id]:
                    self._session.refresh(feed)
                    if feed.backfill_state.get("next_start", 1) != start:
                        continue  # a parallel backfill stored this page meanwhile
                    page_new, page_updated = self._store(feed, entries)
                    new, updated = new + page_new, updated + page_updated
                    # Advance by what came back, in case a blog pages smaller than asked. A page
                    # with nothing new means the end, or a server ignoring start-index (would loop
                    # forever).
                    feed.backfill_state = {
                        "next_start": start + len(entries),
                        "done": page_new == 0,
                    }
                    self._session.commit()
        log.info("feed %s backfill: %d new, %d updated", feed.id, new, updated)
        return BackfillResult(feed, new, updated)

    def _backfill_sitemap(self, feed: Feed, stop: threading.Event | None) -> BackfillResult:
        """Stores the next batch of the sitemap's (else the archive's) posts, from the cutoff on,
        that the feed lacks.

        The first call lists them into `backfill_state["pending"]`; a page that fails or isn't a
        dated article is dropped. Only post-shaped URLs (like the feed's own) are listed, so a
        feed with no documents yet waits for its first refresh.
        """
        state = feed.backfill_state
        if state.get("unsupported"):
            raise BackfillUnsupportedError(feed.id)
        if state.get("done"):
            return BackfillResult(feed, 0, 0)
        if "pending" not in state:
            own = self._documents.urls(feed.id)
            if not own:
                return BackfillResult(feed, 0, 0)
            base = feed.site_url or feed.feed_url
            listing = self._backfill_urls(base, own)
            with feed_locks[feed.id]:
                self._session.refresh(feed)
                if "pending" not in feed.backfill_state:
                    if listing is None:
                        feed.backfill_state = {"done": True, "unsupported": True}
                    else:
                        urls, source = listing
                        feed.backfill_state = {
                            "pending": _sitemap_posts(urls, own, self._held(base)),
                            "done": False,
                        } | ({"source": source.value} if source is DocumentSource.ARCHIVE else {})
                    self._session.commit()
            return self._backfill_sitemap(feed, stop)
        fetched: list[tuple[str, tuple[EntryData, ProcessedContent] | None]] = []
        for url in state["pending"][:SITEMAP_BATCH]:
            if stop is not None and stop.is_set():
                break
            fetched.append((url, self._sitemap_post(url)))
        source = DocumentSource(state.get("source", DocumentSource.SITEMAP))
        stored: list[tuple[Document, set[str]]] = []
        with feed_locks[feed.id], self._session.no_autoflush:
            self._session.refresh(feed)
            pending = feed.backfill_state.get("pending", [])
            if feed.status is FeedStatus.REMOVED or pending[: len(fetched)] != [
                url for url, _ in fetched
            ]:
                return BackfillResult(feed, 0, 0)  # removed, or a parallel call stored these
            held = self._held(feed.site_url or feed.feed_url)
            for url, post in fetched:
                if post is None or {page_key(url), page_key(post[0].url)} & held:
                    continue
                entry, content = post
                key = normalize_url(entry.url)
                if self._documents.get_by_dedupe_key(feed.id, key):
                    continue  # a feed entry whose guid is this URL but whose link differs
                document = Document(feed_id=feed.id, source=source, dedupe_key=key)
                fill(document, entry, content)
                stored.append((self._documents.add(document), {url, entry.url}))
                held.add(page_key(entry.url))
            self._session.flush()  # ids for link_to; the pages are already fetched
            for document, urls in stored:
                self._links.link_to({normalize_url(u) for u in urls}, document.id)
            rest = pending[len(fetched) :]
            feed.backfill_state = feed.backfill_state | {"pending": rest, "done": not rest}
            self._session.commit()
        log.info("feed %s sitemap backfill: %d new, %d left", feed.id, len(stored), len(rest))
        return BackfillResult(feed, len(stored), 0)

    def _held(self, base: str) -> set[str]:
        """Page keys of every document on the site, in any feed or none."""
        return {page_key(url) for url in self._documents.urls_on_host(host(base))}

    def _backfill_urls(self, base: str, own: list[str]) -> tuple[list[str], DocumentSource] | None:
        """The sitemap's page URLs when some are post-shaped, else the archive's, else the
        post-less sitemap's; None when the site has neither."""
        urls = self._sitemap_urls(base)
        if urls and _post_shaped(urls, own):
            return urls, DocumentSource.SITEMAP
        archive = self._archive_urls(base, own)
        if archive is not None:
            return archive, DocumentSource.ARCHIVE
        return None if urls is None else (urls, DocumentSource.SITEMAP)

    def _archive_urls(self, base: str, own: list[str]) -> list[str] | None:
        """Links of the first archive page whose links, or its index pages' links, include a
        post-shaped one; None when no archive page does. At most MAX_SITEMAPS archive and index
        page fetches in all."""
        html, home = self._page(base, "home page") or ("", base)
        homes = {normalize_url(base), normalize_url(home)}
        fetches = 0
        for url in archive_pages(html, home, own):
            if fetches >= MAX_SITEMAPS:
                break
            fetches += 1
            archive = self._page(url, "archive page", required=True)
            # A missing archive often redirects to (or serves) the home page, whose recent posts
            # would pass for a whole archive.
            if archive is None or normalize_url(archive[1]) in homes:
                continue
            links = page_links(*archive)
            for index in index_pages(links, own, CUTOFF.year, CUTOFF.month):
                if fetches >= MAX_SITEMAPS:
                    break
                fetches += 1
                if (body := self._page(index, "archive index page")) is not None:
                    links += page_links(*body)
            if _post_shaped(links, own):
                return links
        return None

    def _page(self, url: str, what: str, *, required: bool = False) -> tuple[str, str] | None:
        """(HTML, URL after redirects), or None when it fails. Only a `required` page's failure
        other than 404/410 raises BackfillFailedError: a home or index page behind a bot wall
        shouldn't fail the listing every tick."""
        try:
            fetched = self._client.fetch(url)
        except FeedFetchError as exc:
            if required and exc.status not in {404, 410}:
                raise BackfillFailedError(f"{what} {url}: {exc}") from exc
            log.info("%s %s: %s", what, url, exc)
            return None
        return (fetched.content or b"").decode("utf-8", errors="replace"), fetched.url or url

    def _sitemap_urls(self, base: str) -> list[str] | None:
        """Every page URL the site's sitemaps list; None when it has none."""
        robots = self._fetch_optional(urljoin(base, "/robots.txt"), "robots.txt") or b""
        listed = robots_sitemaps(robots)
        fallback = urljoin(base, "/sitemap.xml")
        pages = self._crawl_sitemaps(listed) if listed else None
        if pages is None and fallback not in listed:
            pages = self._crawl_sitemaps([fallback])
        return pages

    def _fetch_optional(self, url: str, what: str) -> bytes | None:
        """The body, or None when it's missing (404/410); other failures retry next time."""
        # shortcut: a site that always fails (a bot wall's 403) is retried every tick; give up
        # after N failures if one shows up.
        try:
            return self._client.fetch(url).content or b""
        except FeedFetchError as exc:
            if exc.status in {404, 410}:
                return None
            raise BackfillFailedError(f"{what} {url}: {exc}") from exc

    def _crawl_sitemaps(self, todo: list[str]) -> list[str] | None:
        """Page URLs of these sitemaps and the ones their indexes list; None when none is one."""
        seen: set[str] = set()
        pages: list[str] = []
        found = False
        while todo and len(seen) < MAX_SITEMAPS:
            url = todo.pop(0)
            if url in seen:
                continue
            seen.add(url)
            content = self._fetch_optional(url, "sitemap")
            if content is None:
                continue
            urls, children = parse_sitemap(content)
            found = found or bool(urls or children)
            pages += urls
            todo += children
        if todo:
            log.warning("sitemaps: stopped at %d, %d not read", MAX_SITEMAPS, len(todo))
        return pages if found else None

    def _sitemap_post(self, url: str) -> tuple[EntryData, ProcessedContent] | None:
        """The article at `url` when it's one dated from the cutoff on."""
        # shortcut: one try per page, as for links; retry if transient errors lose posts.
        try:
            fetched = self._client.fetch(url)
            page, final = fetched.content or b"", fetched.url or url
            if host(final) != host(url):
                return None  # a cross-post redirecting off-site isn't this feed's post
            content = extract(page, final)
            if content is None or (content.word_count or 0) < ARTICLE_MIN_WORDS:
                return None
            meta = page_meta(page, final)
        except FeedFetchError as exc:
            log.info("sitemap post %s: %s", url, exc)
            return None
        except Exception:
            log.exception("sitemap post %s: extraction failed", url)
            return None
        # Undated pages are dropped too: they can't be placed against the cutoff.
        if meta.published_at is None or meta.published_at < CUTOFF:
            return None
        entry = EntryData(
            guid=None,
            url=final,
            title=meta.title,
            author=meta.author,
            published_at=meta.published_at,
        )
        return entry, content

    def backfill_unfinished(self, stop: threading.Event | None = None) -> None:
        """Continues every active feed's backfill; a failed page or sitemap is retried next time."""
        ids = [f.id for f in self._feeds.list_active() if not f.backfill_state.get("done")]
        map_in_sessions(self._session, ids, partial(self._backfill_one, stop=stop), stop)

    def _backfill_one(self, session: Session, feed_id: int, stop: threading.Event | None) -> None:
        try:
            IngestionService(session, self._client).backfill_by_id(feed_id, stop)
        except BackfillFailedError as exc:
            log.warning("feed %s backfill: %s", feed_id, exc)
        except BackfillUnsupportedError:
            log.info("feed %s: no sitemap or archive, no backfill", feed_id)
        except Exception:
            session.rollback()
            log.exception("backfill of feed %s failed", feed_id)

    def _get_not_removed(self, feed_id: int) -> Feed:
        feed = self._feeds.get(feed_id)
        if feed is None:
            raise FeedNotFoundError(feed_id)
        # Only removed is refused: a paused or candidate feed is an explicit ask.
        if feed.status is FeedStatus.REMOVED:
            raise FeedRemovedError(feed_id)
        return feed

    def refresh_all(self) -> list[RefreshResult]:
        return self._refresh_each(self._feeds.list_active())

    def refresh_stale(self, max_age: timedelta, stop: threading.Event | None = None) -> None:
        self._refresh_each(self._feeds.list_stale(utcnow() - max_age), stop)

    def _refresh_each(
        self, feeds: list[Feed], stop: threading.Event | None = None
    ) -> list[RefreshResult]:
        return map_in_sessions(self._session, [f.id for f in feeds], self._refresh_one, stop)

    def _refresh_one(self, session: Session, feed_id: int) -> RefreshResult:
        return IngestionService(session, self._client).refresh(session.get_one(Feed, feed_id))

    def refresh(self, feed: Feed) -> RefreshResult:
        # No autoflush: SQLite allows one writer, so a refresh writes only at commit, never while
        # it waits on the network (article pages, up to 30s each) holding the write lock.
        with feed_locks[feed.id], self._session.no_autoflush:
            # Another session may have refreshed it meanwhile (new etag): reload first.
            self._session.refresh(feed)
            try:
                result = self._refresh(feed)
            # Both are raised before any write, so there is nothing to roll back.
            except (FeedFetchError, FeedParseError) as exc:
                result = RefreshResult(
                    feed, RefreshStatus.ERROR, error=str(exc) or type(exc).__name__
                )
                log.warning("feed %s (%s): %s", feed.id, feed.feed_url, result.error)
            except Exception:
                # Still recorded, or the poller would refetch this feed on every tick.
                self._session.rollback()
                log.exception("refresh of feed %s failed", feed.id)
                result = RefreshResult(feed, RefreshStatus.ERROR, error="unexpected error")
            feed.last_fetched_at = utcnow()
            feed.last_fetch_status = result.status.value
            feed.last_fetch_error = result.error
            self._session.commit()
        log.info(
            "feed %s: %s, %d new, %d updated", feed.id, result.status, result.new, result.updated
        )
        return result

    def _refresh(self, feed: Feed) -> RefreshResult:
        fetched = self._client.fetch(feed.feed_url, feed.etag, feed.last_modified)
        if fetched.not_modified:
            return RefreshResult(feed, RefreshStatus.NOT_MODIFIED)
        assert fetched.content is not None
        data = parse(fetched.content)
        # never set back to generic: a blog moving off Blogger keeps its stored backfill state.
        if blogger.is_blogger(data):
            feed.adapter = blogger.NAME
        feed.etag, feed.last_modified = fetched.etag, fetched.last_modified
        feed.title = feed.title or data.title
        feed.site_url = feed.site_url or data.site_url
        new, updated = self._store(feed, data.entries)
        return RefreshResult(feed, RefreshStatus.OK, new=new, updated=updated)

    def _store(self, feed: Feed, entries: list[EntryData]) -> tuple[int, int]:
        """Upserts entries by dedupe key; returns (new, updated)."""
        new = updated = 0
        site_links: dict[str, str] | None = None
        added: dict[str, Document] = {}  # unflushed, so the lookup below can't see them
        for entry in entries:
            key = dedupe_key(feed.id, feed.site_url, entry)
            existing = added.get(key) or self._documents.get_by_dedupe_key(feed.id, key)
            if existing is None:
                # A linked article stored before this feed was followed, or a backfilled one, is
                # keyed by its URL, not the guid: adopt it rather than add a duplicate.
                existing = self._documents.find_by_url(
                    normalize_url(entry.url),
                    feed_id=feed.id,
                    sources=(DocumentSource.LINK, DocumentSource.SITEMAP, DocumentSource.ARCHIVE),
                )
                if existing is not None:
                    existing.dedupe_key = key
            # Rewrite on a changed `updated` date (RSS entries without one stay as first seen), or
            # when a stored stub would now get content.
            edited = (
                existing is not None
                and bool(entry.source_updated_at)
                and (entry.source_updated_at != existing.source_updated_at)
            )
            stub = existing is not None and existing.content_status is ContentStatus.STUB
            if (
                (existing is None or edited or stub)
                and feed.site_url
                and _is_site_url(entry.url, feed.site_url)
            ):
                # Link-out stubs (hamel's talks) only carry the site URL; the site's listing page
                # links the article under the same title. The key stays the feed's: no duplicate.
                # shortcut: refetches the site page each refresh while a stub stays unmatched;
                # remember misses if that gets costly.
                if site_links is None:
                    site_links = self._site_links(feed.site_url)
                url = site_links.get(" ".join((entry.title or "").split()))
                if not url or _is_site_url(url, feed.site_url):
                    url = existing.url if existing else None  # keep a URL resolved earlier
                if url and not _is_site_url(url, feed.site_url):
                    entry = replace(entry, url=url)
            if existing is None:
                document = Document(feed_id=feed.id, source=DocumentSource.FEED, dedupe_key=key)
                fill(document, entry, self._content(entry, feed.site_url))
                self._documents.add(document)
                added[key] = document
                new += 1
                continue
            if edited or stub:
                content = self._content(entry, feed.site_url)
                if edited or content.status is not ContentStatus.STUB:
                    fill(existing, entry, content)
                    updated += 1
        return new, updated

    def _site_links(self, site_url: str) -> dict[str, str]:
        try:
            fetched = self._client.fetch(site_url)
        except FeedFetchError as exc:
            log.warning("site page %s: %s", site_url, exc)
            return {}
        return title_links(fetched.content or b"", fetched.url or site_url)

    def _content(self, entry: EntryData, site_url: str | None) -> ProcessedContent:
        """Feed content, else the article extracted from its page when the entry has a real URL."""
        content = process(entry)
        if content.status is not ContentStatus.STUB or (
            site_url and _is_site_url(entry.url, site_url)
        ):
            return content
        # shortcut: one try per article, no retry of `failed`; add one if transient errors show up.
        # shortcut: one feed's article pages are fetched one after another; parallelize if a feed
        # with many new stubs makes its refresh slow.
        try:
            page = self._client.fetch(entry.url).content
        except FeedFetchError as exc:
            log.warning("article %s: %s", entry.url, exc)
            page = None
        try:
            extracted = extract(page, entry.url) if page else None
        # A third-party parser on an arbitrary page: one bad article mustn't fail every refresh.
        except Exception:
            log.exception("article %s: extraction failed", entry.url)
            extracted = None
        if extracted is None:
            return replace(content, status=ContentStatus.FAILED)
        return replace(extracted, excerpt=content.excerpt or extracted.excerpt)


def _is_site_url(url: str, site_url: str) -> bool:
    return normalize_url(url) == normalize_url(site_url)


def fill(document: Document, entry: EntryData, content: ProcessedContent) -> None:
    document.guid = entry.guid
    document.url = entry.url
    document.title = entry.title
    document.author = entry.author
    document.published_at = entry.published_at
    document.source_updated_at = entry.source_updated_at
    document.excerpt = content.excerpt
    document.content_raw_html = content.raw_html
    document.content_html = content.html
    document.content_text = content.text
    document.content_status = content.status
    document.word_count = content.word_count
    document.fetched_at = utcnow()


def _post_shaped(urls: list[str], own: list[str]) -> bool:
    shapes = {path_shape(url) for url in own} - {None}
    return any(path_shape(url) in shapes for url in urls)


def _sitemap_posts(urls: list[str], own: list[str], held: set[str]) -> list[str]:
    """Sitemap URLs shaped like the feed's own posts, dated (by path) from the cutoff on, whose
    page key isn't held."""
    shapes = {path_shape(url) for url in own} - {None}
    seen = set(held)
    posts: list[str] = []
    for url in urls:
        key = page_key(url)
        if (
            key not in seen
            and path_shape(url) in shapes
            and not dated_before(url, CUTOFF.year, CUTOFF.month)
        ):
            seen.add(key)
            posts.append(url)
    return posts
