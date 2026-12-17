import httpx2 as httpx
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.config import BACKEND_DIR
from blog_aggregator.models import Feed
from blog_aggregator.repos.feed import FeedRepo
from blog_aggregator.services.ingestion import IngestionService

MURAT_FEED_URL = "https://muratbuffalo.blogspot.com/feeds/posts/default"
FIXTURE_FEEDS = BACKEND_DIR / "tests" / "fixtures" / "feeds"


class SeedService:
    """Dev data until T-012's feeds API: the murat feed, or fixture feeds ingested offline (/qa)."""

    def __init__(self, session: Session) -> None:
        self._session = session
        self._feeds = FeedRepo(session)

    def seed(self) -> None:
        if self._feeds.get_by_url(MURAT_FEED_URL) is None:
            self._feeds.add(Feed(feed_url=MURAT_FEED_URL))
            self._session.commit()

    def seed_fixtures(self) -> None:
        ingestion = IngestionService(self._session, FeedClient(httpx.Client(transport=_fixtures)))
        for path in sorted(FIXTURE_FEEDS.glob("*.xml")):
            url = f"fixture://{path.name}"
            feed = self._feeds.get_by_url(url) or self._feeds.add(Feed(feed_url=url))
            ingestion.refresh(feed)


# fixture:// URLs make the app's real client fail on these feeds instead of fetching anything.
_fixtures = httpx.MockTransport(
    lambda request: httpx.Response(200, content=(FIXTURE_FEEDS / request.url.host).read_bytes())
)
