from blog_aggregator.ingestion.adapters.blogger import page_url


def test_page_url_adds_paging_and_keeps_other_params() -> None:
    url = "https://muratbuffalo.blogspot.com/feeds/posts/default?alt=rss"
    assert page_url(url, 151) == f"{url}&start-index=151&max-results=150"


def test_page_url_replaces_existing_paging() -> None:
    url = "https://x.blogspot.com/feeds/posts/default?max-results=5&start-index=9"
    assert (
        page_url(url, 1)
        == "https://x.blogspot.com/feeds/posts/default?start-index=1&max-results=150"
    )
