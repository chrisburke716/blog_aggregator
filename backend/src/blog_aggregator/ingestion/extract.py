import trafilatura

from blog_aggregator.ingestion.content import ProcessedContent, from_html
from blog_aggregator.models import ContentStatus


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
