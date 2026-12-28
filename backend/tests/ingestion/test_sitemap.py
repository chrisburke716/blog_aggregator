import gzip

from blog_aggregator.ingestion.sitemap import (
    dated_before,
    page_key,
    parse_sitemap,
    path_shape,
    robots_sitemaps,
)


def test_a_urlset_gives_its_page_urls() -> None:
    xml = b"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <url><loc> https://a.com/2024/01/x/ </loc><lastmod>2026-12-14</lastmod></url>
  <url><loc>https://a.com/about</loc></url>
</urlset>"""
    assert parse_sitemap(xml) == (["https://a.com/2024/01/x/", "https://a.com/about"], [])


def test_a_sitemap_index_gives_its_child_sitemaps() -> None:
    xml = b"""<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
  <sitemap><loc>https://a.com/post-sitemap.xml</loc></sitemap>
</sitemapindex>"""
    assert parse_sitemap(xml) == ([], ["https://a.com/post-sitemap.xml"])


def test_a_gzipped_sitemap_is_read() -> None:
    xml = b"<urlset><url><loc>https://a.com/p/x</loc></url></urlset>"
    assert parse_sitemap(gzip.compress(xml)) == (["https://a.com/p/x"], [])


def test_html_or_broken_xml_is_no_sitemap() -> None:
    assert parse_sitemap(b"<!doctype html><html><body>Not found</body></html>") == ([], [])
    assert parse_sitemap(b"<urlset><url><loc>x") == ([], [])


def test_robots_sitemap_lines_are_found_case_insensitively() -> None:
    robots = b"User-agent: *\nDisallow: /admin\nsitemap: https://a.com/s1.xml\nSitemap:https://a.com/s2.xml\n"
    assert robots_sitemaps(robots) == ["https://a.com/s1.xml", "https://a.com/s2.xml"]
    assert robots_sitemaps(b"User-agent: *\n") == []


def test_page_key_ignores_doubled_slashes_index_html_trailing_slash_and_scheme() -> None:
    assert page_key("https://huyenchip.com//2023/06/07/x.html") == page_key(
        "http://huyenchip.com/2023/06/07/x.html"
    )
    assert page_key("https://hamel.dev/blog/posts/k8s/index.html") == page_key(
        "https://hamel.dev/blog/posts/k8s/"
    )
    assert page_key("https://www.a.com/p/x") == page_key("https://a.com/p/x")


def test_path_shape_matches_posts_of_the_same_layout_only() -> None:
    post = path_shape("https://s.net/2023/Dec/1/other/")
    assert path_shape("https://s.net/2024/Jan/5/slug/") == post
    for page in [
        "https://s.net/tag/x",
        "https://s.net/archive",
        "https://s.net/about",
        "https://s.net/",
    ]:
        assert path_shape(page) != post
    assert path_shape("https://s.net/") is None
    assert path_shape("https://other.net/2024/Jan/5/slug/") != post
    assert path_shape("https://www.s.net/2024/Jan/5/slug/") == post


def test_one_segment_posts_share_a_shape() -> None:
    assert path_shape("https://ghost.io/my-first-post/") == path_shape("https://ghost.io/another/")


def test_dated_before_reads_year_and_month_from_the_path() -> None:
    assert dated_before("https://s.net/2007/Jan/5/x/", 2022, 11)
    assert dated_before("https://a.com/2022/10/x.html", 2022, 11)
    assert not dated_before("https://a.com/2022/11/x.html", 2022, 11)
    assert not dated_before("https://a.com/2022/x.html", 2022, 11)  # month unknown: fetch it
    assert not dated_before("https://a.com/2023/Dec/1/x/", 2022, 11)
    assert not dated_before("https://a.com/p/some-slug", 2022, 11)
    assert not dated_before("https://a.com/p/2019", 2022, 11)  # last segment: a slug
    assert not dated_before("https://a.com/2022/maybe-later/", 2022, 11)
    assert dated_before("https://a.com/2022/march/x/", 2022, 11)
