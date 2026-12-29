import re
from dataclasses import dataclass
from html.parser import HTMLParser

import nh3

from blog_aggregator.ingestion.types import EntryData
from blog_aggregator.models import ContentStatus

EXCERPT_CHARS = 300
# hamel.dev puts whole posts (400+ words) in <description>; its link-out stubs are <=20 words.
FULL_DESCRIPTION_WORDS = 150
_BLOCK_TAGS = {
    "p", "div", "br", "li", "ul", "ol", "pre", "blockquote", "tr", "table", "section", "article",
    "h1", "h2", "h3", "h4", "h5", "h6", "figure", "hr",
}  # fmt: skip
# Footnote and heading links point at ids; nh3's defaults drop them, leaving `#fn1` with no target.
_ATTRIBUTES = {
    **nh3.ALLOWED_ATTRIBUTES,
    # Passing "*" replaces nh3's built-in generic attributes, so they are restated here.
    "*": {"id", "lang", "title"},
    "a": nh3.ALLOWED_ATTRIBUTES["a"] | {"name"},
}
# nh3 keeps <noscript> content as escaped text, so trackers' no-JS <iframe>s (hamel.dev's Google
# Tag Manager) would show as literal markup. Drop it with its content, like nh3's script/style.
_DROP_WITH_CONTENT = {"script", "style", "noscript"}


@dataclass(frozen=True)
class ProcessedContent:
    status: ContentStatus
    excerpt: str | None
    raw_html: str | None
    html: str | None
    text: str | None
    word_count: int | None


def process(entry: EntryData) -> ProcessedContent:
    summary = html_to_text(clean_html(entry.summary_html)) if entry.summary_html else None
    excerpt = _shorten(summary) if summary else None
    raw = entry.content_html
    if not raw and summary and len(summary.split()) >= FULL_DESCRIPTION_WORDS:
        raw = entry.summary_html
    if not raw:
        return ProcessedContent(ContentStatus.STUB, excerpt, None, None, None, None)
    return from_html(raw, ContentStatus.FULL, excerpt)


def from_html(raw: str, status: ContentStatus, excerpt: str | None = None) -> ProcessedContent:
    html = clean_html(raw)
    text = html_to_text(html)
    return ProcessedContent(
        status=status,
        excerpt=excerpt or _shorten(text),
        raw_html=raw,
        html=html,
        text=text,
        word_count=len(text.split()),
    )


def clean_html(raw: str) -> str:
    return nh3.clean(raw, attributes=_ATTRIBUTES, clean_content_tags=_DROP_WITH_CONTENT)


class _TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in _BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data: str) -> None:
        self.parts.append(data)


def html_to_text(html: str) -> str:
    parser = _TextExtractor()
    parser.feed(html)
    parser.close()
    lines = (
        re.sub(r"[ \t\r\f\v]+", " ", line).strip() for line in "".join(parser.parts).split("\n")
    )
    return "\n".join(line for line in lines if line)


def _shorten(text: str) -> str:
    flat = " ".join(text.split())
    if len(flat) <= EXCERPT_CHARS:
        return flat
    return flat[: EXCERPT_CHARS - 1].rsplit(" ", 1)[0] + "…"
