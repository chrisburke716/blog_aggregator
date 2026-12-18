from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient, FeedFetchError
from blog_aggregator.ingestion.adapters.generic import parse
from blog_aggregator.ingestion.discovery import feed_links
from blog_aggregator.ingestion.types import FeedParseError
from blog_aggregator.models import Feed, FeedStatus
from blog_aggregator.repos.feed import FeedRepo
from blog_aggregator.services.ingestion import FeedNotFoundError, IngestionService

# Candidates are suggestions (M7), not feeds I follow.
NOT_FOLLOWED = {FeedStatus.REMOVED, FeedStatus.CANDIDATE}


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

    def add(self, url: str) -> tuple[Feed, bool]:
        """Follows the feed at `url` (a feed, or a page linking one). Returns the feed and whether it is new.

        Adding is idempotent: an active feed comes back as is; a removed, paused or candidate one turns
        active again (with its old articles) and is refreshed.
        """
        feed = self._feeds.get_by_url(url)
        if feed is None:
            url = self._find_feed_url(url)
            feed = self._feeds.get_by_url(url)
        created = feed is None
        if feed is None:
            feed = self._feeds.add(Feed(feed_url=url))
        elif feed.status is FeedStatus.ACTIVE:
            return feed, False
        feed.status = FeedStatus.ACTIVE
        self._session.commit()
        # shortcut: fetches the feed a second time after _find_feed_url; fine for adding by hand.
        self._ingestion.refresh(feed)
        return feed, created

    def list_followed(self) -> list[Feed]:
        return self._feeds.list_excluding(NOT_FOLLOWED)

    def remove(self, feed_id: int) -> None:
        feed = self._feeds.get(feed_id)
        if feed is None:
            raise FeedNotFoundError(feed_id)
        feed.status = FeedStatus.REMOVED
        self._session.commit()

    def _find_feed_url(self, url: str) -> str:
        content = self._fetch(url)
        try:
            parse(content)
            return url
        except FeedParseError:
            pass
        # shortcut: only <link rel="alternate">, no probing of /feed, /rss.xml; add if a real site needs it.
        links = feed_links(content, url)
        if not links:
            raise NoFeedFoundError(f"No feed found at {url}")
        try:
            parse(self._fetch(links[0]))
        except FeedParseError:
            raise NoFeedFoundError(f"{links[0]} (linked from {url}) is not a feed") from None
        return links[0]

    def _fetch(self, url: str) -> bytes:
        try:
            fetched = self._client.fetch(url)
        except FeedFetchError as exc:
            raise FeedUnreachableError(f"Could not fetch {url}: {exc}") from exc
        assert fetched.content is not None  # no etag sent, so never a 304
        return fetched.content
