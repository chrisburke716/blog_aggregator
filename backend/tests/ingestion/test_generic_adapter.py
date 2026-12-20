from datetime import UTC, datetime
from pathlib import Path

import pytest

from blog_aggregator.ingestion.adapters.generic import parse
from blog_aggregator.ingestion.types import FeedParseError

FEEDS = Path(__file__).parent.parent / "fixtures" / "feeds"


def test_murat_atom_parses_entries_with_full_content() -> None:
    feed = parse((FEEDS / "murat_atom.xml").read_bytes())
    assert len(feed.entries) == 3
    first = feed.entries[0]
    assert first.guid == "tag:blogger.com,1999:blog-8436330762136344379.post-3909258556466838037"
    assert first.url == "https://muratbuffalo.blogspot.com/2026/12/best-of-metadata-in-2026.html"
    assert first.title == "Best of metadata in 2026"
    assert first.author is not None and first.author.startswith("Murat")
    assert first.published_at == datetime(2026, 12, 9, 16, 28, 18, tzinfo=UTC)
    assert first.source_updated_at == datetime(2026, 12, 9, 16, 28, 18, tzinfo=UTC)
    assert first.content_html is not None and len(first.content_html) > 5000


def test_feed_title_and_site_url_come_through() -> None:
    feed = parse((FEEDS / "murat_atom.xml").read_bytes())
    assert feed.title == "Metadata"
    assert feed.site_url == "https://muratbuffalo.blogspot.com/"


def test_rss_entry_without_content_has_summary_only() -> None:
    feed = parse((FEEDS / "hamel_style_rss.xml").read_bytes())
    stub = feed.entries[1]
    assert stub.content_html is None
    assert stub.summary_html == "Slides and video from a conference talk."
    assert feed.entries[0].content_html is not None


def test_garbage_raises_parse_error() -> None:
    with pytest.raises(FeedParseError):
        parse(b"<html><body>not a feed</body></html>")


def test_entry_without_link_uses_id_only_when_it_is_a_url() -> None:
    atom = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>t</title>
    <entry><id>https://x.example.com/p1</id><title>has url id</title></entry>
    <entry><id>tag:blogger.com,1999:post-2</id><title>tag id</title></entry></feed>"""
    feed = parse(atom)
    assert [e.url for e in feed.entries] == ["https://x.example.com/p1"]


def test_hugo_year_1_pubdate_parses_as_undated() -> None:
    rss = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
    <item><title>FAQ</title><link>https://x.example.com/faq/</link>
    <pubDate>Mon, 01 Jan 0001 00:00:00 +0000</pubDate></item>
    <item><title>Post</title><link>https://x.example.com/p/</link>
    <pubDate>Tue, 02 Jan 2024 10:00:00 +0000</pubDate></item></channel></rss>"""
    faq, post = parse(rss).entries
    assert faq.published_at is None
    assert post.published_at == datetime(2024, 1, 2, 10, 0, tzinfo=UTC)


def test_year_1_updated_parses_as_undated() -> None:
    atom = b"""<?xml version="1.0"?><feed xmlns="http://www.w3.org/2005/Atom"><title>t</title>
    <entry><id>https://x.example.com/p1</id><link href="https://x.example.com/p1"/><title>p</title>
    <published>2024-01-02T10:00:00Z</published><updated>0001-01-01T00:00:00Z</updated></entry></feed>"""
    (entry,) = parse(atom).entries
    assert entry.source_updated_at is None
    assert entry.published_at == datetime(2024, 1, 2, 10, 0, tzinfo=UTC)


def test_year_1_with_positive_offset_parses_as_undated() -> None:
    # feedparser turns this into year 100, not year 1.
    rss = b"""<?xml version="1.0"?><rss version="2.0"><channel><title>t</title>
    <item><title>FAQ</title><link>https://x.example.com/faq/</link>
    <pubDate>Mon, 01 Jan 0001 00:00:00 +0100</pubDate></item></channel></rss>"""
    assert parse(rss).entries[0].published_at is None
