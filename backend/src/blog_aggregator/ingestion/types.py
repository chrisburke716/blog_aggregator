from dataclasses import dataclass, field
from datetime import datetime


class FeedParseError(Exception):
    pass


@dataclass(frozen=True)
class EntryData:
    guid: str | None
    url: str
    title: str | None = None
    author: str | None = None
    published_at: datetime | None = None
    source_updated_at: datetime | None = None
    summary_html: str | None = None
    content_html: str | None = None


@dataclass(frozen=True)
class FeedData:
    title: str | None
    site_url: str | None
    generator: str | None = None
    entries: list[EntryData] = field(default_factory=list)
