import pytest

from blog_aggregator.ingestion.links import page_links, skip

ARTICLE = "https://me.example.com/posts/1"


def test_page_links_are_absolute_normalized_http_links_in_page_order_without_the_page_itself() -> (
    None
):
    html = b"""
      <a href="https://x.org/b">first</a>
      <a href="/posts/2">own</a> <a href="//Other.COM/a/">proto</a>
      <a href="https://x.org/b#sec">frag</a> <a href="mailto:me@x.org">m</a>
      <a href="javascript:void(0)">j</a> <a href="#top">top</a> <a href="http://[bad/x">bad</a> <a href="https://me.example.com/posts/1">self</a>
    """
    assert page_links(html.decode(), ARTICLE) == [
        "https://x.org/b",
        "https://me.example.com/posts/2",
        "https://other.com/a",
    ]


@pytest.mark.parametrize(
    "url",
    [
        "https://en.wikipedia.org/wiki/X",
        "https://github.com/a/b",
        "https://news.ycombinator.com/item?id=1",
        "https://www.bsky.app/profile/x",
        "https://blog.example.org/img.PNG",
        "https://blog.example.org/paper.pdf",
        "https://blog.example.org",
        "https://blog.example.org/",
        "https://blog.example.org/blog",
        "https://blog.example.org/blog/",
        "https://me.example.com/posts/2",
        "https://www.me.example.com/about",
        "http://localhost:8000/api/documents",
        "http://127.0.0.1/x",
        "http://192.168.1.1/admin",
        "http://[::1]/x",
    ],
)
def test_skipped(url: str) -> None:
    assert skip(url, ARTICLE)


@pytest.mark.parametrize(
    "url",
    [
        "https://notwikipedia.org/post",
        "https://blog.example.org/blog/post",
        "https://other.example.com/posts/1",
    ],
)
def test_not_skipped(url: str) -> None:
    assert not skip(url, ARTICLE)


def test_www_on_the_article_is_ignored_for_own_site() -> None:
    assert skip("https://me.example.com/x", "https://www.me.example.com/posts/1")
