"""T-030 spike: link volume, resolution hit rate and LLM cost of first-order linked articles.

Run from the repo root (fetches 200 live pages, plus one site root per `no_feed` host):
    sqlite3 data/app.db ".backup $SCRATCH/t030.db"
    uv run --project backend python planning/spikes/t030_links.py $SCRATCH/t030.db [--no-skip]
--no-skip samples without SKIP and NON_HTML, to recheck the skip list.
"""

import random
import sqlite3
import statistics
import sys
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

import httpx2 as httpx

from blog_aggregator.clients.feed import default_http_client
from blog_aggregator.ingestion.dedupe import normalize_url
from blog_aggregator.ingestion.discovery import feed_links
from blog_aggregator.ingestion.extract import extract

CUTOFF = "2022-11-01"
SAMPLE = 200
MIN_WORDS = 150
# Proposed for T-031: false positives (feed + 150 words, not a blog post) and high-volume hosts that never
# advertise an article feed. Matches the domain and its subdomains.
SKIP = {
    "wikipedia.org", "gist.github.com", "github.com", "arxiv.org", "doi.org", "dl.acm.org", "aclanthology.org",
    "usenix.org", "googleusercontent.com", "substackcdn.com", "x.com", "twitter.com", "t.co", "youtube.com",
    "youtu.be", "linkedin.com", "huggingface.co",
}
NON_HTML = (".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".pdf", ".mp4", ".zip")


class Hrefs(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        href = dict(attrs).get("href")
        if tag == "a" and href:
            self.hrefs.append(href)


def links(html: str, base: str) -> set[str]:
    p = Hrefs()
    p.feed(html)
    out = set()
    for href in p.hrefs:
        url = urljoin(base, href.strip())
        if urlsplit(url).scheme in ("http", "https"):
            out.add(normalize_url(url))
    return out


def site(url: str) -> str:
    return (urlsplit(url).hostname or "").removeprefix("www.")


def skipped(url: str) -> bool:
    host = site(url)
    return any(host == d or host.endswith("." + d) for d in SKIP) or urlsplit(url).path.lower().endswith(NON_HTML)


def resolve(http, url: str) -> tuple[str, int, float]:
    start = time.monotonic()
    try:
        r = http.get(url)
        r.raise_for_status()
        page = r.content
        if not feed_links(page, str(r.url)):
            status, words = "no_feed", 0
        else:
            content = extract(page, str(r.url))
            words = (content.word_count or 0) if content else 0
            status = "article" if words >= MIN_WORDS else "not_article"
    except httpx.HTTPError:
        status, words = "failed", 0
    return status, words, time.monotonic() - start


def pct(n: int, d: int) -> str:
    return f"{n} ({100 * n / d:.0f}%)" if d else "0"


def root_has_feed(http: httpx.Client, url: str) -> bool:
    root = f"{urlsplit(url).scheme}://{urlsplit(url).netloc}/"
    try:
        r = http.get(root)
        return r.is_success and bool(feed_links(r.content, str(r.url)))
    except httpx.HTTPError:
        return False


def main(db_path: str, use_skip: bool) -> None:
    db = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    rows = db.execute(
        "select d.url, d.published_at, d.content_html from document d join feed f on f.id = d.feed_id"
        " where f.status = 'active' and d.published_at >= ? and d.content_html is not null",
        (CUTOFF,),
    ).fetchall()
    known = {normalize_url(u) for (u,) in db.execute("select url from document")}

    now = datetime.now(UTC)
    # published_at is stored as "YYYY-MM-DD HH:MM:SS.ffffff"; isoformat's "T" would sort after the boundary day.
    year_ago, quarter_ago = (f"{now - timedelta(days=d):%Y-%m-%d %H:%M:%S}" for d in (365, 91))
    per_article, internal, external_by_article = [], 0, []
    for url, published, html in rows:
        found = links(html, url) - {normalize_url(url)}
        own = {u for u in found if site(u) == site(url)}
        internal += len(own)
        per_article.append(len(found))
        external_by_article.append((published, found - own))

    all_links = [u for _, ext in external_by_article for u in ext]
    distinct = set(all_links)
    already = distinct & known
    unknown = sorted(distinct - known)
    skip = {u for u in unknown if skipped(u)} if use_skip else set()
    to_fetch = sorted(set(unknown) - skip)
    domains = Counter(site(u) for u in all_links)

    def distinct_since(since: str) -> set[str]:
        return {u for p, ext in external_by_article if p >= since for u in ext} - known - skip

    print(f"## Links ({len(rows)} articles, active feeds, published >= {CUTOFF})\n")
    print(f"- links per article: mean {statistics.mean(per_article):.1f}, median {statistics.median(per_article)},"
          f" p90 {statistics.quantiles(per_article, n=10)[-1]:.0f}, zero-link articles {per_article.count(0)}")
    print(f"- own-site links: {internal}; external links: {len(all_links)}")
    print(f"- distinct external URLs: {len(distinct)}, on {len(domains)} domains;"
          f" already documents: {len(already)}; to resolve: {len(unknown)}")
    print(f"- skipped (skip list or non-HTML path): {len(skip)}; left to fetch: {len(to_fetch)}")
    print("- top domains by links: " + ", ".join(f"{d} {n}" for d, n in domains.most_common(25)))

    random.seed(30)
    sample = random.sample(to_fetch, min(SAMPLE, len(to_fetch)))
    with default_http_client() as http, ThreadPoolExecutor(8) as pool:
        t0 = time.monotonic()
        results = list(pool.map(lambda u: resolve(http, u), sample))
        wall = time.monotonic() - t0
        no_feed_hosts = {site(u): u for u, (st, _, _) in zip(sample, results, strict=True) if st == "no_feed"}
        root_hits = sorted(h for h, ok in zip(no_feed_hosts, pool.map(lambda u: root_has_feed(http, u),
                                                                   no_feed_hosts.values()), strict=True) if ok)
    statuses = Counter(s for s, _, _ in results)
    words = [w for s, w, _ in results if s == "article"]
    hit = statuses["article"] / len(sample)

    print(f"\n## Resolution sample ({len(sample)} URLs, {wall:.0f}s wall on 8 threads,"
          f" mean fetch {statistics.mean(t for *_, t in results):.1f}s)\n")
    for s in ("article", "no_feed", "not_article", "failed"):
        print(f"- {s}: {pct(statuses[s], len(sample))}")
    print(f"- `no_feed` hosts whose site root advertises a feed: {len(root_hits)} of {len(no_feed_hosts)}:"
          f" {', '.join(root_hits)}")
    if words:
        print(f"- article words: mean {statistics.mean(words):.0f}, median {statistics.median(words):.0f}")
    by_domain: dict[str, Counter[str]] = {}
    for u, (s, _, _) in zip(sample, results, strict=True):
        by_domain.setdefault(site(u), Counter())[s] += 1
    print("\n| domain | links (all) | sampled | article | no_feed | not_article | failed |\n|---|---|---|---|---|---|---|")
    for d, c in sorted(by_domain.items(), key=lambda kv: -domains[kv[0]]):
        if domains[d] >= 3:
            print(f"| {d} | {domains[d]} | {c.total()} | {c['article']} | {c['no_feed']} | {c['not_article']} | {c['failed']} |")

    print("\n## Volume (distinct URLs left after the skip list × hit rate)\n")
    quarter = len(distinct_since(quarter_ago))
    for label, n in (("(a) all post-cutoff", len(to_fetch)), ("(b) last 12 months", len(distinct_since(year_ago))),
                     ("(c) per month, going forward", quarter / 3)):
        print(f"- {label}: {n:.0f} fetches → ~{n * hit:.0f} linked articles,"
              f" ~{n * wall / len(sample) / 60:.1f} min on 8 threads (sample wall-clock rate)")
    print("\nArticles found: " + ", ".join(u for u, (st, _, _) in zip(sample, results, strict=True) if st == "article"))
    print(f"\nMean article words (for cost): {statistics.mean(words) if words else 0:.0f}")


if __name__ == "__main__":
    main(sys.argv[1], "--no-skip" not in sys.argv)
