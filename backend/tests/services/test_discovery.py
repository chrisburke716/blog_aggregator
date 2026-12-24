from pathlib import Path

from conftest import FakeWeb

from blog_aggregator.services.discovery import discover_feed

MURAT = (Path(__file__).parent.parent / "fixtures" / "feeds" / "murat_atom.xml").read_bytes()
POST = "https://blog.example.com/posts/1"
ROOT = "https://blog.example.com/"
FEED = "https://blog.example.com/feed.xml"
LINKED = b'<html><head><link rel="alternate" type="application/atom+xml" href="/feed.xml">'
BARE = b"<html><head></head><body>post</body></html>"


def test_the_page_link_wins_and_its_feed_comes_back_parsed() -> None:
    web = FakeWeb({POST: LINKED, FEED: MURAT})
    found = discover_feed(web.client, web.client.fetch(POST), POST)
    assert found is not None
    assert found[0] == FEED
    assert found[1].title == "Metadata"
    assert ROOT not in web.requested


def test_a_broken_feed_link_falls_through_to_the_next() -> None:
    page = (
        b'<link rel="alternate" type="application/rss+xml" href="/gone.xml">'
        b'<link rel="alternate" type="application/atom+xml" href="/feed.xml">'
    )
    web = FakeWeb({POST: page, FEED: MURAT})
    found = discover_feed(web.client, web.client.fetch(POST), POST)
    assert found is not None and found[0] == FEED


def test_site_root_is_tried_only_when_asked() -> None:
    web = FakeWeb({POST: BARE, ROOT: LINKED, FEED: MURAT})
    assert discover_feed(web.client, web.client.fetch(POST), POST) is None
    found = discover_feed(web.client, web.client.fetch(POST), POST, site_root=True)
    assert found is not None and found[0] == FEED


def test_no_feed_anywhere_is_none() -> None:
    web = FakeWeb({POST: BARE, ROOT: BARE})
    assert discover_feed(web.client, web.client.fetch(POST), POST, site_root=True) is None
