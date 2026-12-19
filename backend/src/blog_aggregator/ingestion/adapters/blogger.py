from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from blog_aggregator.ingestion.types import FeedData

NAME = "blogger"
PAGE_SIZE = 150  # Blogger serves at most 150 per page (asked for 500 on 2026-12-18, got 150)


def is_blogger(data: FeedData) -> bool:
    return data.generator == "Blogger"


def page_url(feed_url: str, start: int) -> str:
    parts = urlsplit(feed_url)
    query = [(k, v) for k, v in parse_qsl(parts.query) if k not in {"start-index", "max-results"}]
    query += [("start-index", str(start)), ("max-results", str(PAGE_SIZE))]
    return urlunsplit(parts._replace(query=urlencode(query)))
