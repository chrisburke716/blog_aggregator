from pathlib import Path

from blog_aggregator.ingestion.extract import extract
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
