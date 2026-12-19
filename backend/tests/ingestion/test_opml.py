from pathlib import Path

import pytest

from blog_aggregator.ingestion.opml import OpmlParseError, feed_urls

FIXTURE = Path(__file__).parent.parent / "fixtures" / "opml" / "reader_export.opml"


def opml(body: str) -> str:
    return f'<?xml version="1.0"?><opml version="2.0"><head/><body>{body}</body></opml>'


def test_flat_outlines_in_file_order() -> None:
    assert feed_urls(
        opml('<outline xmlUrl="https://b.example/feed"/><outline xmlUrl="https://a.example/rss"/>')
    ) == ["https://b.example/feed", "https://a.example/rss"]


def test_finds_feeds_nested_in_folders_and_skips_folders() -> None:
    assert feed_urls(FIXTURE.read_text()) == [
        "https://muratbuffalo.blogspot.com/feeds/posts/default",
        "https://hamel.dev/index.xml",
        "https://example.com/feed.xml",
    ]


def test_duplicate_and_padded_urls_come_back_once_stripped() -> None:
    assert feed_urls(
        opml('<outline xmlUrl=" https://a.example/rss "/><outline xmlUrl="https://a.example/rss"/>')
    ) == ["https://a.example/rss"]


@pytest.mark.parametrize(
    "text",
    [
        "<opml><body><outline xmlUrl='x'>",
        '<rss><channel><outline xmlUrl="https://a.example/rss"/></channel></rss>',
        opml('<outline text="empty folder"/>'),
        "",
    ],
    ids=["malformed", "not-opml-root", "no-feeds", "empty"],
)
def test_not_opml_raises(text: str) -> None:
    with pytest.raises(OpmlParseError):
        feed_urls(text)


def test_entity_expansion_bomb_is_refused() -> None:
    entities = '<!ENTITY a "aaaaaaaaaa">' + "".join(
        f'<!ENTITY {chr(98 + i)} "{f"&{chr(97 + i)};" * 10}">' for i in range(9)
    )
    bomb = (
        f'<?xml version="1.0"?><!DOCTYPE opml [{entities}]>'
        + opml('<outline xmlUrl="https://a.example/&j;"/>').split("?>", 1)[1]
    )
    with pytest.raises(OpmlParseError):
        feed_urls(bomb)


def test_external_entity_is_never_read(tmp_path: Path) -> None:
    secret = tmp_path / "secret.txt"
    secret.write_text("SECRET")
    doc = (
        f'<?xml version="1.0"?><!DOCTYPE opml [<!ENTITY x SYSTEM "{secret.as_uri()}">]>'
        '<opml><body><outline xmlUrl="https://a.example/&x;"/></body></opml>'
    )
    try:
        urls = feed_urls(doc)
    except OpmlParseError:
        return
    assert not any("SECRET" in u for u in urls)
