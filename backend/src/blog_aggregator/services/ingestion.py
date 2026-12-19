import logging
import threading
from dataclasses import dataclass, replace
from datetime import timedelta
from enum import StrEnum

from sqlalchemy.orm import Session, sessionmaker

from blog_aggregator.clients.feed import FeedClient, FeedFetchError
from blog_aggregator.ingestion.adapters import blogger
from blog_aggregator.ingestion.adapters.generic import parse
from blog_aggregator.ingestion.content import ProcessedContent, process
from blog_aggregator.ingestion.dedupe import dedupe_key, normalize_url
from blog_aggregator.ingestion.extract import extract
from blog_aggregator.ingestion.types import EntryData, FeedParseError
from blog_aggregator.models import ContentStatus, Document, DocumentSource, Feed, FeedStatus
from blog_aggregator.models.base import utcnow
from blog_aggregator.repos.document import DocumentRepo
from blog_aggregator.repos.feed import FeedRepo

log = logging.getLogger(__name__)

# shortcut: fixed staleness for the startup refresh, replace with the M3 scheduler interval.
STALE_AFTER = timedelta(minutes=60)

# Startup and manual refreshes of the same feed would race on the (feed_id, dedupe_key) insert.
_refresh_lock = threading.Lock()


class FeedNotFoundError(Exception):
    pass


class FeedRemovedError(Exception):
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


class IngestionService:
    def __init__(self, session: Session, client: FeedClient) -> None:
        self._session = session
        self._client = client
        self._feeds = FeedRepo(session)
        self._documents = DocumentRepo(session)

    def refresh_by_id(self, feed_id: int) -> RefreshResult:
        feed = self._feeds.get(feed_id)
        if feed is None:
            raise FeedNotFoundError(feed_id)
        # Only removed is refused: refreshing a paused or candidate feed is an explicit ask.
        if feed.status is FeedStatus.REMOVED:
            raise FeedRemovedError(feed_id)
        return self.refresh(feed)

    def refresh_all(self) -> list[RefreshResult]:
        # shortcut: one feed after another inside the request (30s timeout each), so dead
        # feeds make Refresh slow; use the thread pool (architecture.md) once feeds grow.
        return self._refresh_each(self._feeds.list_active())

    def refresh_stale(self, max_age: timedelta) -> None:
        self._refresh_each(self._feeds.list_stale(utcnow() - max_age))

    def _refresh_each(self, feeds: list[Feed]) -> list[RefreshResult]:
        results = []
        for feed in feeds:
            feed_id = feed.id
            try:
                results.append(self.refresh(feed))
            except Exception:
                self._session.rollback()
                log.exception("refresh of feed %s failed", feed_id)
                results.append(RefreshResult(feed, RefreshStatus.ERROR, error="unexpected error"))
        return results

    def refresh(self, feed: Feed) -> RefreshResult:
        with _refresh_lock:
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
        if blogger.is_blogger(data):
            feed.adapter = blogger.NAME
        feed.etag, feed.last_modified = fetched.etag, fetched.last_modified
        feed.title = feed.title or data.title
        feed.site_url = feed.site_url or data.site_url
        new = updated = 0
        for entry in data.entries:
            key = dedupe_key(feed.id, feed.site_url, entry)
            existing = self._documents.get_by_dedupe_key(feed.id, key)
            if existing is None:
                document = Document(feed_id=feed.id, source=DocumentSource.FEED, dedupe_key=key)
                _fill(document, entry, self._content(entry, feed.site_url))
                self._documents.add(document)
                new += 1
                continue
            # Rewrite on a changed `updated` date (RSS entries without one stay as first seen), or
            # when a stored stub would now get content.
            edited = bool(entry.source_updated_at) and (
                entry.source_updated_at != existing.source_updated_at
            )
            if edited or existing.content_status is ContentStatus.STUB:
                content = self._content(entry, feed.site_url)
                if edited or content.status is not ContentStatus.STUB:
                    _fill(existing, entry, content)
                    updated += 1
        return RefreshResult(feed, RefreshStatus.OK, new=new, updated=updated)

    def _content(self, entry: EntryData, site_url: str | None) -> ProcessedContent:
        """Feed content, else the article extracted from its page when the entry has a real URL."""
        content = process(entry)
        if content.status is not ContentStatus.STUB or (
            site_url and normalize_url(entry.url) == normalize_url(site_url)
        ):
            return content
        # shortcut: one try per article, no retry of `failed`; add one if transient errors show up.
        try:
            page = self._client.fetch(entry.url).content
        except FeedFetchError as exc:
            log.warning("article %s: %s", entry.url, exc)
            page = None
        extracted = extract(page, entry.url) if page else None
        if extracted is None:
            return replace(content, status=ContentStatus.FAILED)
        return replace(extracted, excerpt=content.excerpt or extracted.excerpt)


def _fill(document: Document, entry: EntryData, content: ProcessedContent) -> None:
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


def refresh_stale_feeds(session_factory: sessionmaker[Session], client: FeedClient) -> None:
    """Entry point for a background thread: refreshes stale active feeds in its own session."""
    try:
        with session_factory() as session:
            IngestionService(session, client).refresh_stale(STALE_AFTER)
    except Exception:
        log.exception("startup refresh failed")
