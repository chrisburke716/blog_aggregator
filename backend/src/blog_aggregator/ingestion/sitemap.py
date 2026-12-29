import calendar
import gzip
import re
from urllib.parse import urlsplit
from xml.etree import ElementTree

_MONTHS = {
    name.lower(): i
    for names in (calendar.month_abbr, calendar.month_name)
    for i, name in enumerate(names)
    if name
}


def parse_sitemap(content: bytes) -> tuple[list[str], list[str]]:
    """(page URLs, child sitemap URLs) of a sitemap or an index; both empty when it isn't one."""
    if content[:2] == b"\x1f\x8b":
        try:
            content = gzip.decompress(content)
        except OSError, EOFError:
            return [], []
    try:
        # Expat refuses entity-expansion bombs and ElementTree never fetches external entities.
        root = ElementTree.fromstring(content)
    except ElementTree.ParseError:
        return [], []
    kind = _local(root.tag)
    if kind not in {"urlset", "sitemapindex"}:
        return [], []
    locs = [
        (el.text or "").strip()
        for item in root
        for el in item
        if _local(el.tag) == "loc" and (el.text or "").strip()
    ]
    return (locs, []) if kind == "urlset" else ([], locs)


def robots_sitemaps(robots: bytes) -> list[str]:
    text = robots.decode("utf-8", errors="replace")
    return re.findall(r"(?im)^\s*sitemap:\s*(\S+)", text)


def host(url: str) -> str:
    """Lowercase host without `www.`: a feed and its sitemap may disagree on it."""
    return urlsplit(url.strip()).netloc.lower().removeprefix("www.")


def page_key(url: str) -> str:
    """Host and path, so one post's URL spellings across feed and sitemap compare equal."""
    return host(url) + "/" + "/".join(_segments(urlsplit(url.strip()).path))


def path_shape(url: str) -> tuple[str, str, int] | None:
    """Host, first path segment with digits as 0, and depth: posts of one blog share it, its tag,
    archive and about pages mostly don't. None for the home page. One-segment paths share one
    shape (`/my-post/`): the segment is the slug, and the article checks drop `/about`."""
    segments = _segments(urlsplit(url.strip()).path)
    if not segments:
        return None
    first = re.sub(r"\d", "0", segments[0]) if len(segments) > 1 else ""
    return host(url), first, len(segments)


def dated_before(url: str, year: int, month: int, *, last_is_date: bool = False) -> bool:
    """True when the path dates the post (`/2007/`, `/2007/05/`, `/2007/May/`) before year-month.

    A year counts only before another segment: as the last one it's a slug, unless `last_is_date`
    (an archive's year page, `/2007/`).
    """
    segments = _segments(urlsplit(url).path)
    for i, segment in enumerate(segments if last_is_date else segments[:-1]):
        if re.fullmatch(r"(19|20)\d\d", segment):
            found = int(segment)
            if found != year:
                return found < year
            if i + 1 == len(segments):
                return False
            following = segments[i + 1].lower()
            if following.isdigit() and 1 <= int(following) <= 12:
                return int(following) < month
            return _MONTHS.get(following, 13) < month
    return False


def _segments(path: str) -> list[str]:
    segments = [s for s in path.split("/") if s]
    if segments and re.fullmatch(r"index\.html?", segments[-1]):
        segments.pop()
    return segments


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]
