import logging
import threading
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import timedelta
from enum import StrEnum
from functools import partial

from sqlalchemy.orm import Session, sessionmaker

from blog_aggregator.clients.decisions import DecisionClient
from blog_aggregator.clients.feed import FeedClient, FeedFetchError
from blog_aggregator.ingestion.adapters import blogger
from blog_aggregator.ingestion.adapters.generic import parse
from blog_aggregator.ingestion.content import ProcessedContent, process
from blog_aggregator.ingestion.dedupe import dedupe_key, normalize_url
from blog_aggregator.ingestion.discovery import title_links
from blog_aggregator.ingestion.extract import extract
from blog_aggregator.ingestion.types import EntryData, FeedParseError
from blog_aggregator.models import ContentStatus, Document, DocumentSource, Feed, FeedStatus
from blog_aggregator.models.base import utcnow
from blog_aggregator.repos.document import DocumentRepo
from blog_aggregator.repos.feed import FeedRepo
from blog_aggregator.services.parallel import StoppedError, map_in_sessions
from blog_aggregator.services.scoring import ScoringService

log = logging.getLogger(__name__)

# Polls more often than the interval: a feed is at most interval + TICK old, and a laptop waking
# from sleep catches up within one tick.
TICK = timedelta(minutes=5)

# Two refreshes of one feed would race on the (feed_id, dedupe_key) insert.
feed_locks: defaultdict[int, threading.Lock] = defaultdict(threading.Lock)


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
        self._documents = DocumentRepo(session)

    def refresh_by_id(self, feed_id: int) -> RefreshResult:
        return self.refresh(self._get_not_removed(feed_id))

    def backfill_by_id(self, feed_id: int, stop: threading.Event | None = None) -> BackfillResult:
        """Fetches the feed's older pages until the end, committing after each page.

        Raises BackfillFailedError for a failed page; earlier pages stay stored and the next call
        resumes at the failed page. Stops early when `stop` is set or the feed is removed.
        """
        feed = self._get_not_removed(feed_id)
        if feed.adapter != blogger.NAME:
            raise BackfillUnsupportedError(feed_id)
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

    def backfill_unfinished(self, stop: threading.Event | None = None) -> None:
        """Continues every active Blogger feed's backfill; a failed page is retried next time."""
        ids = [
            f.id
            for f in self._feeds.list_active()
            if f.adapter == blogger.NAME and not f.backfill_state.get("done")
        ]
        map_in_sessions(self._session, ids, partial(self._backfill_one, stop=stop), stop)

    def _backfill_one(self, session: Session, feed_id: int, stop: threading.Event | None) -> None:
        try:
            IngestionService(session, self._client).backfill_by_id(feed_id, stop)
        except BackfillFailedError as exc:
            log.warning("feed %s backfill: %s", feed_id, exc)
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
                # A linked article stored before this feed was followed is keyed by its URL, not
                # the guid: adopt it rather than add a duplicate.
                existing = self._documents.find_by_url(
                    normalize_url(entry.url), feed_id=feed.id, source=DocumentSource.LINK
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


def poll_feeds(
    session_factory: sessionmaker[Session],
    client: FeedClient,
    interval: timedelta,
    stop: threading.Event,
    decisions: DecisionClient | None = None,
) -> None:
    """Background thread: each tick refreshes feeds older than `interval`, continues unfinished
    backfills, then scores unscored articles if `decisions` is set, until `stop` is set. The first
    tick runs at once."""
    while True:
        try:
            with session_factory() as session:
                service = IngestionService(session, client)
                service.refresh_stale(interval, stop)
                service.backfill_unfinished(stop)
        except StoppedError:
            return
        except Exception:
            log.exception("feed poll failed")
        if decisions is not None:
            try:
                with session_factory() as session:
                    ScoringService(session, decisions).score_pending(stop)
            except StoppedError:
                return
            except Exception:
                log.exception("scoring failed")
        if stop.wait(TICK.total_seconds()):
            return
