from blog_aggregator.ingestion.archive import archive_pages, index_pages

SITE = "https://blog.example.com/"
OWN = [SITE + "2024/8/21/harvest-season/"]


def test_the_home_pages_archive_link_comes_before_the_fixed_paths() -> None:
    home = '<a href="/blog-archive">Old posts</a><a href="https://other.com/archive/">x</a>'
    assert archive_pages(home, SITE, OWN) == [
        SITE + "blog-archive",
        SITE + "archive/",
        SITE + "archives/",
    ]


def test_without_an_archive_link_only_the_fixed_paths_are_tried() -> None:
    assert archive_pages('<a href="/about">About</a>', SITE, OWN) == [
        SITE + "archive/",
        SITE + "archives/",
    ]


def test_a_home_link_to_a_fixed_path_is_listed_once() -> None:
    assert archive_pages('<a href="/archive/">archive</a>', SITE, OWN) == [
        SITE + "archive",
        SITE + "archives/",
    ]


def test_index_pages_are_same_host_non_post_links_not_dated_before_the_cutoff() -> None:
    links = [
        SITE.rstrip("/"),
        SITE + "2024/2/13/a-post",
        SITE + "about",
        SITE + "2007",
        SITE + "2021/5",
        SITE + "2022",
        SITE + "2023/1",
        "https://other.com/2024",
    ]
    assert index_pages(links, OWN, 2022, 11) == [SITE + "about", SITE + "2022", SITE + "2023/1"]


def test_a_home_link_shaped_like_a_post_is_not_an_archive() -> None:
    home = '<a href="/2024/1/9/archive-day/">post</a>'
    assert archive_pages(home, SITE, OWN) == [SITE + "archive/", SITE + "archives/"]
