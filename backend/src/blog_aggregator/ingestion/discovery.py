from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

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


def title_links(html: bytes, base_url: str) -> dict[str, str]:
    """Absolute href of each `<a>` by its whitespace-collapsed text; the first one wins."""
    parser = _AnchorParser()
    parser.feed(html.decode("utf-8", errors="replace"))
    parser.close()
    links: dict[str, str] = {}
    for text, href in parser.anchors:
        url = urljoin(base_url, href)
        if urlsplit(url).scheme in {"http", "https"}:
            links.setdefault(text, url)
    return links


class _AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.anchors: list[tuple[str, str]] = []
        self._href: str | None = None
        self._text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "a":
            self._href = dict(attrs).get("href") or None
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._href is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "a" and self._href is not None:
            text = " ".join("".join(self._text).split())
            if text:
                self.anchors.append((text, self._href.strip()))
            self._href = None
