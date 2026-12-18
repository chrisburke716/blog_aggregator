from pydantic import HttpUrl, TypeAdapter, ValidationError
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient, FeedFetchError, FetchResult
from blog_aggregator.ingestion.adapters.generic import parse
from blog_aggregator.ingestion.discovery import feed_links
from blog_aggregator.ingestion.types import FeedParseError
from blog_aggregator.models import Feed, FeedStatus
from blog_aggregator.repos.feed import FeedRepo
from blog_aggregator.services.ingestion import FeedNotFoundError, IngestionService

# Candidates are suggestions (M7), not feeds I follow.
NOT_FOLLOWED = {FeedStatus.REMOVED, FeedStatus.CANDIDATE}
_HTTP_URL = TypeAdapter(HttpUrl)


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
        """Follows the feed at `url` (a feed or a page linking one). Returns (feed, is_new).

        Idempotent: an active feed comes back as is; a removed, paused or candidate one turns active
        again (with its old articles) and is refreshed.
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
        fetched = self._fetch(url)
        if _is_feed(fetched):
            return url
        # shortcut: only <link rel="alternate">, no probing of /feed etc.; add if a site needs it.
        for link in feed_links(fetched.content or b"", fetched.url or url):
            try:
                link = str(_HTTP_URL.validate_python(link))
                if _is_feed(self._fetch(link)):
                    return link
            except ValidationError, FeedUnreachableError:
                continue
        raise NoFeedFoundError(f"No feed found at {url}")

    def _fetch(self, url: str) -> FetchResult:
        try:
            return self._client.fetch(url)
        except FeedFetchError as exc:
            raise FeedUnreachableError(f"Could not fetch {url}: {exc}") from exc


def _is_feed(fetched: FetchResult) -> bool:
    try:
        parse(fetched.content or b"")
        return True
    except FeedParseError:
        return False
