from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

from blog_aggregator.ingestion.dedupe import normalize_url

# From T-030: false positives (a feed and 150+ words, not a blog post), aggregators that pass with
# site-root discovery, and high-volume hosts that never advertise an article feed. A domain and its
# subdomains.
SKIP_DOMAINS = frozenset(
    {
        "wikipedia.org", "gist.github.com", "github.com", "huggingface.co", "arxiv.org", "doi.org",
        "dl.acm.org", "aclanthology.org", "usenix.org", "googleusercontent.com", "substackcdn.com",
        "x.com", "twitter.com", "t.co", "linkedin.com", "youtube.com", "youtu.be",
        "news.ycombinator.com", "lobste.rs", "archive.is", "pypi.org", "bsky.app", "amazon.com",
        "scholar.google.com",
    }
)  # fmt: skip
NON_HTML = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".pdf", ".mp4", ".zip")


def page_links(html: str, base_url: str) -> set[str]:
    """Normalized absolute http(s) links of a page, the page itself excluded."""
    parser = _HrefParser()
    parser.feed(html)
    parser.close()
    links: set[str] = set()
    for href in parser.hrefs:
        try:
            url = normalize_url(urljoin(base_url, href))
        except ValueError:  # e.g. a malformed IPv6 host in someone's HTML
            continue
        if urlsplit(url).scheme in {"http", "https"}:
            links.add(url)
    return links - {normalize_url(base_url)}


def skip(url: str, from_url: str) -> bool:
    """Not worth fetching: skip-listed domain, non-HTML file, a homepage or blog index, or a link
    to the linking article's own site."""
    parts = urlsplit(url)
    host = _host(url)
    path = parts.path.lower().rstrip("/")
    return (
        any(host == d or host.endswith("." + d) for d in SKIP_DOMAINS)
        or path.endswith(NON_HTML)
        # Homepages and blog indexes pass the feed + 150-word test.
        or path == ""
        or path.endswith("/blog")
        or host == _host(from_url)
    )


def _host(url: str) -> str:
    host = (urlsplit(url).hostname or "").lower()
    return host.removeprefix("www.")


class _HrefParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        href = dict(attrs).get("href") if tag == "a" else None
        if href and href.strip():
            self.hrefs.append(href.strip())
