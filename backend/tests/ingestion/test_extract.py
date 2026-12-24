from datetime import UTC, datetime
from pathlib import Path

from blog_aggregator.ingestion.extract import extract, page_meta
from blog_aggregator.models import ContentStatus

PAGE = (Path(__file__).parent.parent / "fixtures" / "pages" / "hamel_judges.html").read_bytes()
URL = "https://hamel.example.com/blog/posts/judges/"


def test_article_is_extracted_without_the_page_chrome() -> None:
    result = extract(PAGE, URL)
    assert result is not None
    assert result.status is ContentStatus.EXTRACTED
    assert result.text is not None and "held-out set" in result.text
    assert "About Hamel" not in result.text and "newsletter" not in result.text
    assert result.html is not None and "<a " in result.html and "<pre>" in result.html
    assert result.raw_html is not None and "<nav>" not in result.raw_html
    assert result.word_count is not None and result.word_count > 100


def test_page_with_no_article_gives_nothing() -> None:
    assert extract(b"<html><body></body></html>", URL) is None


def test_page_meta_reads_title_author_and_date() -> None:
    page = (
        b"<html><head><title>Ignored</title><meta property='og:title' content='On judges'>"
        b"<meta name='author' content='Ann B'>"
        b"<meta property='article:published_time' content='2021-03-04T10:00:00Z'></head>"
        b"<body><p>x</p></body></html>"
    )
    meta = page_meta(page, URL)
    assert meta.title == "On judges"
    assert meta.author == "Ann B"
    assert meta.published_at == datetime(2021, 3, 4, 12, tzinfo=UTC)


def test_page_meta_without_a_date_is_undated() -> None:
    meta = page_meta(b"<html><head><title>T</title></head><body><p>x</p></body></html>", URL)
    assert meta.title == "T"
    assert meta.published_at is None
