from dataclasses import dataclass
from datetime import UTC, datetime

import trafilatura

from blog_aggregator.ingestion.content import ProcessedContent, from_html
from blog_aggregator.models import ContentStatus

# Shorter pages are link lists, product pages and stubs.
ARTICLE_MIN_WORDS = 150


def extract(page: bytes, url: str) -> ProcessedContent | None:
    """The article in a web page, sanitized like feed content; None when there is no article."""
    html = trafilatura.extract(
        page,
        url=url,
        output_format="html",
        include_formatting=True,
        include_links=True,
        include_images=True,
    )
    return from_html(html, ContentStatus.EXTRACTED) if html else None


@dataclass(frozen=True)
class PageMeta:
    title: str | None
    author: str | None
    published_at: datetime | None


def page_meta(page: bytes, url: str) -> PageMeta:
    """Title, author and publish date a page declares, for articles not in a feed."""
    meta = trafilatura.extract_metadata(page.decode("utf-8", errors="replace"), default_url=url)
    try:
        # trafilatura gives a date only: noon UTC shows the same calendar day within UTC±12.
        published = (
            datetime.strptime(meta.date, "%Y-%m-%d").replace(hour=12, tzinfo=UTC)
            if meta.date
            else None
        )
    except ValueError:
        published = None
    return PageMeta(meta.title or None, meta.author or None, published)
