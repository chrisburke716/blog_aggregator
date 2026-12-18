from blog_aggregator.ingestion.discovery import feed_links

PAGE = "https://example.com/blog/"


def links(head: str) -> list[str]:
    return feed_links(f"<html><head>{head}</head><body>hi</body></html>".encode(), PAGE)


def test_finds_rss_and_atom_links_in_document_order() -> None:
    assert links(
        '<link rel="alternate" type="application/atom+xml" href="https://example.com/atom.xml">'
        '<link rel="alternate" type="application/rss+xml" href="https://example.com/rss.xml">'
    ) == ["https://example.com/atom.xml", "https://example.com/rss.xml"]


def test_resolves_relative_href_against_page_url() -> None:
    assert links('<link rel="alternate" type="application/rss+xml" href="feed.xml">') == [
        "https://example.com/blog/feed.xml"
    ]


def test_ignores_other_rels_and_non_feed_types() -> None:
    assert (
        links(
            '<link rel="stylesheet" type="text/css" href="/style.css">'
            '<link rel="alternate" type="text/html" hreflang="fr" href="/fr/">'
            '<link rel="icon" type="application/rss+xml" href="/odd.xml">'
        )
        == []
    )


def test_matches_rel_and_type_case_insensitively() -> None:
    assert links('<LINK REL="Alternate" TYPE="Application/RSS+XML" HREF="/f">') == [
        "https://example.com/f"
    ]


def test_page_without_feed_links_gives_empty_list() -> None:
    assert links("<title>No feeds</title>") == []
