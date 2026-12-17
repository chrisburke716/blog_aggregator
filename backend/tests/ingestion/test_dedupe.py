from datetime import UTC, datetime

from blog_aggregator.ingestion.dedupe import dedupe_key
from blog_aggregator.ingestion.types import EntryData

SITE = "https://hamel.example.com/"


def _entry(**overrides: object) -> EntryData:
    fields: dict[str, object] = {
        "guid": "tag:post-1",
        "url": "https://hamel.example.com/blog/posts/evals/",
        "title": "A talk",
        "published_at": datetime(2024, 6, 3, tzinfo=UTC),
        **overrides,
    }
    return EntryData(**fields)  # type: ignore[arg-type]


def test_guid_is_the_key() -> None:
    assert dedupe_key(1, SITE, _entry()) == "tag:post-1"


def test_guid_equal_to_site_url_falls_back_to_normalized_link() -> None:
    entry = _entry(
        guid="https://hamel.example.com", url="HTTPS://Hamel.example.com/blog/posts/evals/#top"
    )
    assert dedupe_key(1, SITE, entry) == "https://hamel.example.com/blog/posts/evals"


def test_missing_guid_falls_back_to_link() -> None:
    assert dedupe_key(1, SITE, _entry(guid=None)) == "https://hamel.example.com/blog/posts/evals"


def test_guid_and_link_both_site_url_fall_back_to_stable_hash() -> None:
    entry = _entry(guid=SITE, url=SITE)
    key = dedupe_key(1, SITE, entry)
    assert key.startswith("sha256:")
    assert dedupe_key(1, SITE, entry) == key
    assert dedupe_key(1, SITE, _entry(guid=SITE, url=SITE, title="Other talk")) != key
