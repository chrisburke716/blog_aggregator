import re
from dataclasses import dataclass
from html.parser import HTMLParser

import nh3

from blog_aggregator.ingestion.types import EntryData
from blog_aggregator.models import ContentStatus

EXCERPT_CHARS = 300
_BLOCK_TAGS = {
    "p", "div", "br", "li", "ul", "ol", "pre", "blockquote", "tr", "table", "section", "article",
    "h1", "h2", "h3", "h4", "h5", "h6", "figure", "hr",
}  # fmt: skip


@dataclass(frozen=True)
class ProcessedContent:
    status: ContentStatus
    excerpt: str | None
    raw_html: str | None
    html: str | None
    text: str | None
    word_count: int | None


def process(entry: EntryData) -> ProcessedContent:
    summary = html_to_text(nh3.clean(entry.summary_html)) if entry.summary_html else None
    excerpt = _shorten(summary) if summary else None
    if not entry.content_html:
        return ProcessedContent(ContentStatus.STUB, excerpt, None, None, None, None)
    html = nh3.clean(entry.content_html)
    text = html_to_text(html)
    return ProcessedContent(
        status=ContentStatus.FULL,
        excerpt=excerpt or _shorten(text),
        raw_html=entry.content_html,
        html=html,
        text=text,
        word_count=len(text.split()),
    )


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
