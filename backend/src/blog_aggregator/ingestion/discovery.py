from html.parser import HTMLParser
from urllib.parse import urljoin

FEED_TYPES = {"application/rss+xml", "application/atom+xml"}


def feed_links(html: bytes, base_url: str) -> list[str]:
    """Feed URLs a page advertises with `<link rel="alternate">`, in document order."""
    parser = _LinkParser()
    parser.feed(html.decode("utf-8", errors="replace"))
    parser.close()
    return [urljoin(base_url, href) for href in parser.hrefs]


class _LinkParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        a = {k: (v or "").strip() for k, v in attrs}
        if (
            tag == "link"
            and "alternate" in a.get("rel", "").lower().split()
            and a.get("type", "").lower() in FEED_TYPES
            and a.get("href")
        ):
            self.hrefs.append(a["href"])
