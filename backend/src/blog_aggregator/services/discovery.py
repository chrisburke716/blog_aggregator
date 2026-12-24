from urllib.parse import urljoin

from pydantic import HttpUrl, TypeAdapter, ValidationError

from blog_aggregator.clients.feed import FeedClient, FeedFetchError, FetchResult
from blog_aggregator.ingestion.adapters.generic import parse
from blog_aggregator.ingestion.dedupe import normalize_url
from blog_aggregator.ingestion.discovery import feed_links
from blog_aggregator.ingestion.types import FeedData, FeedParseError

_HTTP_URL = TypeAdapter(HttpUrl)


def discover_feed(
    client: FeedClient, page: FetchResult, page_url: str, *, site_root: bool = False
) -> tuple[str, FeedData] | None:
    """The first feed a page advertises (`<link rel="alternate">`) that parses, with its contents.

    With `site_root`, a page without one falls back to the site's homepage: many blogs advertise
    their feed only there.
    """
    base = page.url or page_url
    for link in feed_links(page.content or b"", base):
        if found := _feed_at(client, link):
            return found
    root = urljoin(base, "/")
    if not site_root or normalize_url(root) == normalize_url(base):
        return None
    try:
        home = client.fetch(root)
    except FeedFetchError:
        return None
    return discover_feed(client, home, root)


def is_feed(fetched: FetchResult) -> bool:
    try:
        parse(fetched.content or b"")
        return True
    except FeedParseError:
        return False


def _feed_at(client: FeedClient, url: str) -> tuple[str, FeedData] | None:
    try:
        url = str(_HTTP_URL.validate_python(url))
        return url, parse(client.fetch(url).content or b"")
    except ValidationError, FeedFetchError, FeedParseError:
        return None
