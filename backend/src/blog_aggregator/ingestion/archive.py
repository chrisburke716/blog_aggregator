from urllib.parse import urljoin, urlsplit

from blog_aggregator.ingestion.dedupe import normalize_url
from blog_aggregator.ingestion.links import page_links
from blog_aggregator.ingestion.sitemap import dated_before, host, path_shape

FIXED_PATHS = ("/archive/", "/archives/")


def archive_pages(home_html: str, home_url: str, own: list[str]) -> list[str]:
    """Archive pages to try in order: the home page's same-host links whose path says `archive`
    and that aren't shaped like the feed's posts (`/archives/000123.html`), then the fixed paths."""
    shapes = {path_shape(url) for url in own} - {None}
    linked = [
        url
        for url in page_links(home_html, home_url)
        if host(url) == host(home_url)
        and "archive" in urlsplit(url).path.lower()
        and path_shape(url) not in shapes
    ]
    seen = {normalize_url(url) for url in linked}
    fixed = [urljoin(home_url, path) for path in FIXED_PATHS]
    return linked + [url for url in fixed if normalize_url(url) not in seen]


def index_pages(links: list[str], own: list[str], year: int, month: int) -> list[str]:
    """The archive page's links to read for posts: same-host pages that aren't post-shaped (year
    and month pages, but also tags and nav), minus those whose path dates them before year-month."""
    shapes = {path_shape(url) for url in own}
    sites = {host(url) for url in own}
    return [
        url
        for url in links
        if host(url) in sites
        and path_shape(url) not in shapes | {None}
        and not dated_before(url, year, month, last_is_date=True)
    ]
