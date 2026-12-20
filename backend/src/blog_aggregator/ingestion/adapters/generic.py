import time
from datetime import UTC, datetime
from typing import Any

import feedparser

from blog_aggregator.ingestion.types import EntryData, FeedData, FeedParseError


def parse(content: bytes) -> FeedData:
    # Sanitizing is content.py's job (nh3); the raw column keeps the HTML as received.
    parsed = feedparser.parse(content, sanitize_html=False)
    # bozo alone isn't fatal: real feeds often have small XML errors and still parse fine.
    if not parsed.entries and (parsed.bozo or not parsed.version):
        raise FeedParseError(str(parsed.get("bozo_exception") or "not a feed"))
    return FeedData(
        title=parsed.feed.get("title"),
        site_url=parsed.feed.get("link"),
        generator=parsed.feed.get("generator"),
        entries=[entry for e in parsed.entries if (entry := _entry(e))],
    )


def _entry(e: Any) -> EntryData | None:
    # feedparser copies a missing link from the id (guidislink), and Atom ids are often tag: URIs.
    url = e.get("link")
    if not url or not url.startswith(("http://", "https://")):
        return None
    content = e.get("content")
    return EntryData(
        guid=e.get("id"),
        url=url,
        title=e.get("title"),
        author=e.get("author"),
        published_at=_utc(e.get("published_parsed")),
        # dict.get skips feedparser's deprecated updated->published alias.
        source_updated_at=_utc(dict.get(e, "updated_parsed")),
        summary_html=e.get("summary"),
        content_html=content[0].value if content else None,
    )


def _utc(value: time.struct_time | None) -> datetime | None:
    # feedparser normalizes *_parsed to UTC. Hugo sends year 1 for pages with no date, which
    # feedparser can shift to a later year (100 at +0100), so treat anything before 1900 as undated.
    if not value or value.tm_year < 1900:
        return None
    return datetime(*value[:6], tzinfo=UTC)
