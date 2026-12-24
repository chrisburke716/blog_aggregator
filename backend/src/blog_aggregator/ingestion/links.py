from html.parser import HTMLParser
from ipaddress import ip_address
from urllib.parse import urljoin, urlsplit

from blog_aggregator.ingestion.dedupe import normalize_url

# False positives (a feed and 150+ words, not a blog post), aggregators that pass with site-root
# discovery, and high-volume hosts that never advertise an article feed. A domain and its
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


def page_links(html: str, base_url: str) -> list[str]:
    """Normalized absolute http(s) links of a page in page order, once each, the page itself
    excluded."""
    parser = _HrefParser()
    parser.feed(html)
    parser.close()
    links: dict[str, None] = {}
    for href in parser.hrefs:
        try:
            url = normalize_url(urljoin(base_url, href))
        except ValueError:  # e.g. a malformed IPv6 host in someone's HTML
            continue
        if urlsplit(url).scheme in {"http", "https"}:
            links[url] = None
    links.pop(normalize_url(base_url), None)
    return list(links)


def skip(url: str, from_url: str | None) -> bool:
    """Not worth fetching: skip-listed domain, non-HTML file, a homepage or blog index, a local or
    IP-address host (a feed's HTML mustn't make us probe the LAN), or a link to the linking
    article's own site (`from_url`; None skips that check)."""
    parts = urlsplit(url)
    host = _host(url)
    path = parts.path.lower().rstrip("/")
    return (
        any(host == d or host.endswith("." + d) for d in SKIP_DOMAINS)
        or path.endswith(NON_HTML)
        # Homepages and blog indexes pass the feed + 150-word test.
        or path == ""
        or path.endswith("/blog")
        or host == "localhost"
        or _is_ip(host)
        or (from_url is not None and host == _host(from_url))
    )


def _is_ip(host: str) -> bool:
    try:
        ip_address(host)
        return True
    except ValueError:
        return False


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
