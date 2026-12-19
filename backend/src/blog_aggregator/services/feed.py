import logging
from dataclasses import dataclass
from enum import StrEnum

from pydantic import HttpUrl, TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient, FeedFetchError, FetchResult
from blog_aggregator.ingestion.adapters.generic import parse
from blog_aggregator.ingestion.discovery import feed_links
from blog_aggregator.ingestion.opml import OpmlParseError as OpmlParseError  # for routers
from blog_aggregator.ingestion.opml import feed_urls
from blog_aggregator.ingestion.types import FeedParseError
from blog_aggregator.models import Feed, FeedStatus
from blog_aggregator.repos.feed import FeedRepo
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

    def remove(self, feed_id: int) -> None:
        feed = self._feeds.get(feed_id)
        if feed is None:
            raise FeedNotFoundError(feed_id)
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
