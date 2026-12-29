import logging
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum

from pydantic import HttpUrl, TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient, FeedFetchError, FetchResult
from blog_aggregator.ingestion.opml import OpmlParseError as OpmlParseError  # for routers
from blog_aggregator.ingestion.opml import feed_urls
from blog_aggregator.models import Feed, FeedStatus
from blog_aggregator.repos.feed import FeedRepo
from blog_aggregator.services.discovery import discover_feed, is_feed
from blog_aggregator.services.ingestion import FeedNotFoundError, IngestionService
from blog_aggregator.services.parallel import map_in_sessions

# Candidates are suggestions (M7), not feeds I follow.
NOT_FOLLOWED = {FeedStatus.REMOVED, FeedStatus.CANDIDATE}
_HTTP_URL = TypeAdapter(HttpUrl)

log = logging.getLogger(__name__)


class AddOutcome(StrEnum):
    CREATED = "created"
    REFOLLOWED = "refollowed"
    ALREADY_FOLLOWING = "already_following"


class ImportStatus(StrEnum):
    ADDED = "added"
    ALREADY_FOLLOWING = "already_following"
    FAILED = "failed"


@dataclass(frozen=True)
class ImportRow:
    url: str
    status: ImportStatus
    feed: Feed | None = None
    error: str | None = None


@dataclass(frozen=True)
class CandidateFeed:
    feed: Feed
    articles: int
    saved: int
    cited_by: int


@dataclass(frozen=True)
class GraphNode:
    feed: Feed
    cited: int  # linking articles into it, summed over its incoming edges


@dataclass(frozen=True)
class FeedGraph:
    nodes: list[GraphNode]
    edges: list[tuple[int, int, int]]  # (from feed id, to feed id, linking articles)


class NoFeedFoundError(Exception):
    pass


class FeedUnreachableError(Exception):
    pass


class FeedService:
    def __init__(self, session: Session, client: FeedClient) -> None:
        self._session = session
        self._client = client
        self._feeds = FeedRepo(session)
        self._ingestion = IngestionService(session, client)

    def add(self, url: str) -> tuple[Feed, AddOutcome]:
        """Follows the feed at `url` (a feed or a page linking one).

        Idempotent: an active feed comes back as is; a removed, paused or candidate one turns active
        again (with its old articles) and is refreshed.
        """
        feed = self._feeds.get_by_url(url)
        if feed is None:
            url = self._find_feed_url(url)
            feed = self._feeds.get_by_url(url)
        if feed is None:
            try:
                feed, outcome = self._feeds.add(Feed(feed_url=url)), AddOutcome.CREATED
            except IntegrityError:
                # A parallel add of the same feed won (an OPML file listing a blog's homepage and
                # its feed URL).
                self._session.rollback()
                if self._feeds.get_by_url(url) is None:
                    raise
                return self.add(url)
        elif feed.status is FeedStatus.ACTIVE:
            return feed, AddOutcome.ALREADY_FOLLOWING
        else:
            outcome = AddOutcome.REFOLLOWED
        feed.status = FeedStatus.ACTIVE
        self._session.commit()
        # shortcut: fetches the feed a second time after _find_feed_url; fine for adding by hand.
        self._ingestion.refresh(feed)
        return feed, outcome

    def import_opml(self, text: str) -> list[ImportRow]:
        """Adds every feed in an OPML file; one feed failing doesn't stop the rest."""
        return map_in_sessions(
            self._session,
            feed_urls(text),
            lambda session, url: FeedService(session, self._client)._import_one(url),
        )

    def list_followed(self) -> list[Feed]:
        return self._feeds.list_excluding(NOT_FOLLOWED)

    def get(self, feed_id: int) -> Feed:
        feed = self._feeds.get(feed_id)
        if feed is None:
            raise FeedNotFoundError(feed_id)
        return feed

    def list_candidates(self) -> list[CandidateFeed]:
        return [CandidateFeed(*row) for row in self._feeds.candidates_with_counts()]

    def graph(self) -> FeedGraph:
        edges = self._feeds.citation_edges()
        cited: Counter[int] = Counter()
        for _, dst, n in edges:
            cited[dst] += n
        followed = self._feeds.list_excluding([FeedStatus.CANDIDATE, FeedStatus.REMOVED])
        followed_ids = {f.id for f in followed}
        # candidates cited once are most of them and bury the rest
        kept = {dst for dst, n in cited.items() if dst not in followed_ids and n >= 2}
        feeds = sorted([*followed, *self._feeds.list_by_ids(kept)], key=lambda f: f.id)
        nodes = [GraphNode(f, cited[f.id]) for f in feeds]
        return FeedGraph(nodes, [e for e in edges if e[1] in followed_ids or e[1] in kept])

    def remove(self, feed_id: int) -> None:
        feed = self.get(feed_id)
        feed.status = FeedStatus.REMOVED
        self._session.commit()

    def _import_one(self, raw_url: str) -> ImportRow:
        try:
            url = str(_HTTP_URL.validate_python(raw_url))
        except ValidationError:
            return ImportRow(raw_url, ImportStatus.FAILED, error="Not an http(s) URL")
        try:
            feed, outcome = self.add(url)
        except (NoFeedFoundError, FeedUnreachableError) as exc:
            return ImportRow(raw_url, ImportStatus.FAILED, error=str(exc))
        except Exception:
            self._session.rollback()
            log.exception("import of %s failed", raw_url)
            return ImportRow(raw_url, ImportStatus.FAILED, error="unexpected error")
        if outcome is AddOutcome.ALREADY_FOLLOWING:
            return ImportRow(raw_url, ImportStatus.ALREADY_FOLLOWING, feed)
        return ImportRow(raw_url, ImportStatus.ADDED, feed)

    def _find_feed_url(self, url: str) -> str:
        fetched = self._fetch(url)
        if is_feed(fetched):
            return url
        # shortcut: no site-root fallback or /feed probing for adds by hand; add if a site needs it.
        if found := discover_feed(self._client, fetched, url):
            return found[0]
        raise NoFeedFoundError(f"No feed found at {url}")

    def _fetch(self, url: str) -> FetchResult:
        try:
            return self._client.fetch(url)
        except FeedFetchError as exc:
            raise FeedUnreachableError(f"Could not fetch {url}: {exc}") from exc
