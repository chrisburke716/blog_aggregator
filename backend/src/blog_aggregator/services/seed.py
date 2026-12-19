import httpx2 as httpx
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.config import BACKEND_DIR
from blog_aggregator.models import Feed, FeedStatus
from blog_aggregator.repos.feed import FeedRepo
from blog_aggregator.services.ingestion import IngestionService

MURAT_FEED_URL = "https://muratbuffalo.blogspot.com/feeds/posts/default"
FIXTURE_FEEDS = BACKEND_DIR / "tests" / "fixtures" / "feeds"


class SeedService:
    """Dev data: the murat feed, or fixture feeds ingested offline (/qa)."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._feeds = FeedRepo(session)

    def seed(self) -> None:
        if self._feeds.get_by_url(MURAT_FEED_URL) is None:
            self._feeds.add(Feed(feed_url=MURAT_FEED_URL))
            self._session.commit()

    def seed_fixtures(self) -> None:
        client = FeedClient(httpx.Client(transport=_fixtures))
        ingestion = IngestionService(self._session, client)
        try:
            for path in sorted(FIXTURE_FEEDS.glob("*.xml")):
                url = f"fixture://{path.name}"
                # paused: never polled at startup, but a manual refresh still works.
                feed = self._feeds.get_by_url(url) or self._feeds.add(
                    Feed(feed_url=url, status=FeedStatus.PAUSED)
                )
                ingestion.refresh(feed)
        finally:
            client.close()


def _serve_fixture(request: httpx.Request) -> httpx.Response:
    # Article pages linked from fixture feeds aren't served, so their stubs end up `failed`.
    path = FIXTURE_FEEDS / request.url.host
    return httpx.Response(200, content=path.read_bytes()) if path.is_file() else httpx.Response(404)


# fixture:// URLs make the app's real client fail on these feeds instead of fetching anything.
_fixtures = httpx.MockTransport(_serve_fixture)
