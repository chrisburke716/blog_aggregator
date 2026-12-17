import hashlib
from urllib.parse import urlsplit, urlunsplit

from blog_aggregator.ingestion.types import EntryData


def dedupe_key(feed_id: int, site_url: str | None, entry: EntryData) -> str:
    """guid, else normalized link, else a hash. Link-out stubs use the site URL as guid and link."""
    site = normalize_url(site_url) if site_url else None
    if entry.guid and normalize_url(entry.guid) != site:
        return entry.guid
    link = normalize_url(entry.url)
    if link != site:
        return link
    published = entry.published_at.isoformat() if entry.published_at else ""
    digest = hashlib.sha256(f"{feed_id}\n{entry.title or ''}\n{published}".encode()).hexdigest()
    return f"sha256:{digest}"


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), parts.query, "")
    )
