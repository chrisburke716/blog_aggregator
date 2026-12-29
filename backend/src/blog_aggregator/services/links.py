import logging
import threading
from collections import defaultdict
from dataclasses import replace
from functools import partial
from urllib.parse import urlsplit

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient, FeedFetchError
from blog_aggregator.ingestion.content import ProcessedContent, process
from blog_aggregator.ingestion.dedupe import dedupe_key, normalize_url
from blog_aggregator.ingestion.extract import ARTICLE_MIN_WORDS, extract, page_meta
from blog_aggregator.ingestion.links import page_links, skip
from blog_aggregator.ingestion.types import EntryData, FeedData
from blog_aggregator.models import (
    ContentStatus,
    Document,
    DocumentLink,
    DocumentSource,
    Feed,
    FeedStatus,
    LinkStatus,
)
from blog_aggregator.models.base import utcnow
from blog_aggregator.repos.document import DocumentRepo
from blog_aggregator.repos.feed import FeedRepo
from blog_aggregator.repos.link import DocumentLinkRepo
from blog_aggregator.services.discovery import discover_feed
from blog_aggregator.services.ingestion import feed_locks, fill
from blog_aggregator.services.parallel import map_in_sessions
from blog_aggregator.services.scoring import CUTOFF

log = logging.getLogger(__name__)


class LinkService:
    """Turns links in followed-feed articles into `source=link` documents of candidate feeds.

    `document_link` is the queue: extracting links writes `pending` rows, resolving settles them,
    so a stopped pass resumes where it left off.
    """

    def __init__(self, session: Session, client: FeedClient) -> None:
        self._session = session
        self._client = client
        self._documents = DocumentRepo(session)
        self._feeds = FeedRepo(session)
        self._links = DocumentLinkRepo(session)

    def run(self, stop: threading.Event | None = None) -> None:
        self.extract_pending()
        self.resolve_pending(stop)

    def extract_pending(self) -> int:
        """Records the links of followed-feed articles from the cutoff on (first order only),
        settling what needs no fetch. No network, one commit."""
        documents = self._documents.pending_link_extraction(CUTOFF)
        now = utcnow()
        for doc in documents:
            urls = page_links(doc.content_html or "", doc.url)
            settled = self._links.resolved(urls)
            # shortcut: rows extracted before T-032 are in URL order, not page order; re-extract
            # if the detail's link order ever matters for old articles.
            for url in urls:
                target = self._documents.find_by_url(url)
                if target is not None and target.id != doc.id:
                    status, target_id = LinkStatus.ARTICLE, target.id
                elif skip(url, doc.url):
                    status, target_id = LinkStatus.SKIPPED, None
                elif url in settled:
                    status, target_id = settled[url].status, settled[url].target_document_id
                else:
                    status, target_id = LinkStatus.PENDING, None
                self._links.add(
                    DocumentLink(
                        from_document_id=doc.id,
                        url=url,
                        status=status,
                        target_document_id=target_id,
                    )
                )
            doc.links_extracted_at = now
        self._session.commit()
        return len(documents)

    def resolve_pending(self, stop: threading.Event | None = None) -> None:
        """Fetches each pending URL once, one host at a time per worker (polite to small blogs)."""
        by_host: defaultdict[str, list[str]] = defaultdict(list)
        for url in self._links.pending_urls():
            by_host[urlsplit(url).hostname or ""].append(url)
        map_in_sessions(self._session, list(by_host.values()), partial(self._host, stop=stop), stop)
        log.info("links: %d URLs queued on %d hosts", sum(map(len, by_host.values())), len(by_host))

    def _host(self, session: Session, urls: list[str], stop: threading.Event | None) -> None:
        service = LinkService(session, self._client)
        for url in urls:
            if stop is not None and stop.is_set():
                return
            try:
                service._settle(url)
            # A write failing (database locked) leaves the URL pending for the next pass; the
            # host's other URLs and the other hosts carry on.
            except Exception:
                session.rollback()
                log.exception("link %s: could not record", url)

    def _settle(self, url: str) -> None:
        try:
            status, target_id = self._resolve(url)
        # A third-party parser on an arbitrary page: recorded, so a bad page isn't retried forever.
        except Exception:
            self._session.rollback()
            log.exception("link %s failed", url)
            status, target_id = LinkStatus.FAILED, None
        self._links.set_status(url, status, target_id)
        if target_id is not None:
            self._links.link_to({url}, target_id)
        self._session.commit()

    def _resolve(self, url: str) -> tuple[LinkStatus, int | None]:
        # shortcut: `failed` is final, a timeout is never retried; retry old ones if posts get lost.
        try:
            fetched = self._client.fetch(url)
        except FeedFetchError as exc:
            log.info("link %s: %s", url, exc)
            return LinkStatus.FAILED, None
        page = fetched.content or b""
        final = normalize_url(fetched.url or url)
        if final != url:
            if known := self._documents.find_by_url(final):
                return LinkStatus.ARTICLE, known.id
            # A shortener landing on a skipped host, or a dead post redirecting to a homepage.
            if skip(final, None):
                return LinkStatus.SKIPPED, None
        # Checked before the feed: it costs no requests.
        extracted = extract(page, final)
        if extracted is None or (extracted.word_count or 0) < ARTICLE_MIN_WORDS:
            return LinkStatus.NOT_ARTICLE, None
        found = discover_feed(self._client, fetched, url, site_root=True)
        if found is None:
            return LinkStatus.NO_FEED, None
        feed = self._feed(*found)
        with feed_locks[feed.id]:
            entry = next(
                (e for e in found[1].entries if normalize_url(e.url) in {url, final}), None
            )
            if entry is None:
                meta = page_meta(page, final)
                entry = EntryData(
                    guid=None,
                    url=fetched.url or url,
                    title=meta.title,
                    author=meta.author,
                    published_at=meta.published_at,
                )
                key, content = final, extracted
            else:
                key, content = dedupe_key(feed.id, feed.site_url, entry), _content(entry, extracted)
            document = self._documents.get_by_dedupe_key(
                feed.id, key
            ) or self._documents.find_by_url(final, feed_id=feed.id)
            if document is None:
                document = Document(feed_id=feed.id, source=DocumentSource.LINK, dedupe_key=key)
                fill(document, entry, content)
                self._documents.add(document)
                self._session.flush()
            # Committed under the lock, with the feed, as a refresh does: a refresh of this feed
            # right after must see the document to adopt it, not add a duplicate.
            self._links.set_status(url, LinkStatus.ARTICLE, document.id)
            self._session.commit()
        return LinkStatus.ARTICLE, document.id

    def _feed(self, feed_url: str, data: FeedData) -> Feed:
        """The feed at `feed_url` whatever its status, else a new candidate (not polled), flushed
        only: it is committed with its document, so a failure leaves no empty candidate."""
        # shortcut: feed URLs match exactly, as in FeedService.add; a followed feed spelled
        # differently (trailing slash) gets a duplicate candidate.
        feed = self._feeds.get_by_url(feed_url)
        if feed is not None:
            return feed
        try:
            feed = self._feeds.add(
                Feed(
                    feed_url=feed_url,
                    status=FeedStatus.CANDIDATE,
                    title=data.title,
                    site_url=data.site_url,
                )
            )
        except IntegrityError:
            # Another host's link found the same feed first.
            self._session.rollback()
            feed = self._feeds.get_by_url(feed_url)
            if feed is None:
                raise
        return feed


def _content(entry: EntryData, extracted: ProcessedContent) -> ProcessedContent:
    content = process(entry)
    if content.status is ContentStatus.STUB:
        return replace(extracted, excerpt=content.excerpt or extracted.excerpt)
    return content
