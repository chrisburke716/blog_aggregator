from collections.abc import Callable
from pathlib import Path

import httpx2 as httpx
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from blog_aggregator.api.deps import get_feed_client
from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.models import (
    Document,
    DocumentLink,
    DocumentSource,
    Feed,
    FeedStatus,
    LinkStatus,
    Triage,
)

MURAT = (Path(__file__).parent.parent / "fixtures" / "feeds" / "murat_atom.xml").read_bytes()


def use_feed(client: TestClient, handler: Callable[[httpx.Request], httpx.Response]) -> None:
    fake = FeedClient(httpx.Client(transport=httpx.MockTransport(handler)))
    client.app.dependency_overrides[get_feed_client] = lambda: fake  # type: ignore[attr-defined]


def test_refresh_returns_counts_and_stores_documents(
    client: TestClient, session: Session, engine: Engine, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    session.commit()
    use_feed(client, lambda _: httpx.Response(200, content=MURAT))

    response = client.post(f"/api/feeds/{feed.id}/refresh")

    assert response.status_code == 200
    assert response.json() == {
        "feed_id": feed.id, "feed_title": "Metadata", "status": "ok", "new": 3, "updated": 0,
        "error": None,
    }  # fmt: skip
    with Session(engine) as fresh:
        assert fresh.scalar(select(func.count()).select_from(Document)) == 3


def test_refresh_unknown_feed_is_404(client: TestClient) -> None:
    use_feed(client, lambda _: httpx.Response(200, content=MURAT))
    assert client.post("/api/feeds/9999/refresh").status_code == 404


def test_refresh_removed_feed_is_409(
    client: TestClient, session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(status=FeedStatus.REMOVED)
    session.commit()
    use_feed(client, lambda _: httpx.Response(200, content=MURAT))
    assert client.post(f"/api/feeds/{feed.id}/refresh").status_code == 409


def test_fetch_failure_is_502_with_the_error_recorded(
    client: TestClient, session: Session, engine: Engine, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    session.commit()
    use_feed(client, lambda _: httpx.Response(503))

    response = client.post(f"/api/feeds/{feed.id}/refresh")

    assert response.status_code == 502
    assert response.json()["status"] == "error"
    assert response.json()["error"] == "HTTP 503"
    with Session(engine) as fresh:
        stored = fresh.get(Feed, feed.id)
        assert stored is not None and stored.last_fetch_error == "HTTP 503"


def test_refresh_all_is_200_with_a_result_per_active_feed(
    client: TestClient, session: Session, make_feed: Callable[..., Feed]
) -> None:
    good = make_feed(feed_url="https://good.example.com/feed")
    broken = make_feed(feed_url="https://broken.example.com/feed", title="Broken blog")
    make_feed(status=FeedStatus.PAUSED)
    session.commit()
    use_feed(
        client,
        lambda r: httpx.Response(503 if r.url.host == "broken.example.com" else 200, content=MURAT),
    )

    response = client.post("/api/feeds/refresh")

    assert response.status_code == 200
    assert [(r["feed_id"], r["feed_title"], r["status"], r["new"]) for r in response.json()] == [
        (good.id, "Metadata", "ok", 3),
        (broken.id, "Broken blog", "error", 0),
    ]


FEED_URL = "https://blog.example.com/feed.xml"


def serve_only(url: str, body: bytes) -> Callable[[httpx.Request], httpx.Response]:
    return lambda r: httpx.Response(200, content=body) if str(r.url) == url else httpx.Response(404)


def test_add_feed_is_201_with_the_feed(client: TestClient) -> None:
    use_feed(client, serve_only(FEED_URL, MURAT))

    response = client.post("/api/feeds", json={"url": FEED_URL})

    assert response.status_code == 201
    body = response.json()
    assert body["feed_url"] == FEED_URL
    assert (body["title"], body["status"], body["last_fetch_status"]) == (
        "Metadata",
        "active",
        "ok",
    )
    assert body["last_fetched_at"] is not None
    assert set(body) == {
        "id", "feed_url", "site_url", "title", "status", "last_fetched_at", "last_fetch_status",
        "last_fetch_error",
    }  # fmt: skip


def test_adding_an_existing_feed_is_200(
    client: TestClient, session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(feed_url=FEED_URL)
    session.commit()
    use_feed(client, serve_only(FEED_URL, MURAT))

    response = client.post("/api/feeds", json={"url": FEED_URL})

    assert response.status_code == 200
    assert response.json()["id"] == feed.id


def test_add_non_http_url_is_422(client: TestClient) -> None:
    use_feed(client, serve_only(FEED_URL, MURAT))
    assert client.post("/api/feeds", json={"url": "ftp://blog.example.com/feed"}).status_code == 422


def test_add_page_with_no_feed_is_422_with_a_message(client: TestClient) -> None:
    use_feed(client, serve_only(FEED_URL, b"<html><title>hi</title></html>"))

    response = client.post("/api/feeds", json={"url": FEED_URL})

    assert response.status_code == 422
    assert response.json() == {"detail": f"No feed found at {FEED_URL}"}


def test_add_fetch_failure_is_502_with_a_message(client: TestClient) -> None:
    use_feed(client, lambda _: httpx.Response(500))

    response = client.post("/api/feeds", json={"url": FEED_URL})

    assert response.status_code == 502
    assert response.json() == {"detail": f"Could not fetch {FEED_URL}: HTTP 500"}


def test_list_feeds_returns_followed_feeds(
    client: TestClient, session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed(title="Kept")
    make_feed(status=FeedStatus.REMOVED)
    session.commit()

    response = client.get("/api/feeds")

    assert response.status_code == 200
    assert [(f["id"], f["title"]) for f in response.json()] == [(feed.id, "Kept")]


def test_delete_feed_is_204_and_idempotent(
    client: TestClient, session: Session, engine: Engine, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    session.commit()

    assert client.delete(f"/api/feeds/{feed.id}").status_code == 204
    assert client.delete(f"/api/feeds/{feed.id}").status_code == 204
    with Session(engine) as fresh:
        got = fresh.get(Feed, feed.id)
        assert got is not None
        assert got.status is FeedStatus.REMOVED


def test_delete_unknown_feed_is_404(client: TestClient) -> None:
    assert client.delete("/api/feeds/999").status_code == 404


def test_backfill_returns_counts_and_done(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    blogger_archive: Callable[..., Callable[[httpx.Request], httpx.Response]],
) -> None:
    feed = make_feed(adapter="blogger")
    session.commit()
    use_feed(client, blogger_archive(160))

    response = client.post(f"/api/feeds/{feed.id}/backfill")

    assert response.status_code == 200
    assert response.json() == {"feed_id": feed.id, "new": 160, "updated": 0}


def test_a_generic_feeds_backfill_loads_its_sitemap_posts(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    site = "https://blog.example.com/"
    feed = make_feed(feed_url=site + "feed.xml", site_url=site)
    make_document(feed=feed, url=site + "2024/01/05/held/")
    session.commit()
    post = site + "2024/02/01/new/"
    body = " ".join(f"w{i}" for i in range(200))
    pages = {
        "/sitemap.xml": f"<urlset xmlns='http://www.sitemaps.org/schemas/sitemap/0.9'>"
        f"<url><loc>{post}</loc></url></urlset>",
        "/2024/02/01/new/": "<html><head><title>New</title>"
        "<meta property='article:published_time' content='2024-02-01'></head>"
        f"<body><article><p>{body}</p></article></body></html>",
    }
    use_feed(
        client,
        lambda r: (
            httpx.Response(200, text=pages[r.url.path])
            if r.url.path in pages
            else httpx.Response(404)
        ),
    )

    response = client.post(f"/api/feeds/{feed.id}/backfill")

    assert response.status_code == 200
    assert response.json() == {"feed_id": feed.id, "new": 1, "updated": 0}


def test_backfill_fetch_failure_is_502_with_the_error(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    blogger_archive: Callable[..., Callable[[httpx.Request], httpx.Response]],
) -> None:
    feed = make_feed(adapter="blogger")
    session.commit()
    use_feed(client, blogger_archive(160, fail_at={151}))

    response = client.post(f"/api/feeds/{feed.id}/backfill")

    assert response.status_code == 502
    assert response.json() == {"detail": "HTTP 503"}


def test_backfill_errors_are_404_and_409(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    generic, removed = make_feed(), make_feed(adapter="blogger", status=FeedStatus.REMOVED)
    make_document(feed=generic)  # the site serves no sitemap
    session.commit()
    use_feed(client, lambda _: httpx.Response(200, content=MURAT))

    assert client.post("/api/feeds/9999/backfill").status_code == 404
    assert client.post(f"/api/feeds/{removed.id}/backfill").status_code == 409
    response = client.post(f"/api/feeds/{generic.id}/backfill")
    assert response.status_code == 409
    assert response.json() == {"detail": "Feed has no sitemap, archive page or Blogger archive"}


def opml(*urls: str) -> str:
    outlines = "".join(f'<outline xmlUrl="{u}"/>' for u in urls)
    return f'<?xml version="1.0"?><opml version="2.0"><body>{outlines}</body></opml>'


def test_import_is_200_with_a_row_per_feed(
    client: TestClient, session: Session, make_feed: Callable[..., Feed]
) -> None:
    followed = make_feed(feed_url="https://old.example.com/feed.xml")
    session.commit()
    new_url, down_url = "https://new.example.com/feed.xml", "https://down.example.com/feed.xml"
    use_feed(
        client,
        lambda r: (
            httpx.Response(200, content=MURAT) if str(r.url) == new_url else httpx.Response(404)
        ),
    )

    response = client.post(
        "/api/feeds/import", json={"opml": opml(new_url, followed.feed_url, down_url)}
    )

    assert response.status_code == 200
    rows = response.json()
    assert [(r["url"], r["status"]) for r in rows] == [
        (new_url, "added"),
        (followed.feed_url, "already_following"),
        (down_url, "failed"),
    ]
    assert rows[0]["feed"]["title"] == "Metadata"
    assert rows[1]["feed"]["id"] == followed.id
    assert rows[2]["feed"] is None and "HTTP 404" in rows[2]["error"]


def test_import_of_text_that_is_not_opml_is_422(client: TestClient) -> None:
    use_feed(client, lambda _: httpx.Response(200, content=MURAT))
    response = client.post("/api/feeds/import", json={"opml": "<html>hi</html>"})
    assert response.status_code == 422
    assert response.json() == {"detail": "Not an OPML file"}


def test_import_over_the_size_cap_is_422(client: TestClient) -> None:
    use_feed(client, lambda _: httpx.Response(200, content=MURAT))
    response = client.post("/api/feeds/import", json={"opml": "x" * 1_000_001})
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "string_too_long"


def test_candidates_lists_candidate_feeds_with_their_counts(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    followed = make_feed(title="Murat")
    candidate = make_feed(title="Other blog", status=FeedStatus.CANDIDATE)
    linked = make_document(feed=candidate, source=DocumentSource.LINK, triage=Triage.SAVED)
    session.add(
        DocumentLink(
            from_document_id=make_document(feed=followed).id,
            url=linked.url,
            status=LinkStatus.ARTICLE,
            target_document_id=linked.id,
        )
    )
    session.commit()

    response = client.get("/api/feeds/candidates")

    assert response.status_code == 200
    (item,) = response.json()
    assert (item["id"], item["title"], item["status"]) == (candidate.id, "Other blog", "candidate")
    assert (item["articles"], item["saved"], item["cited_by"]) == (1, 1, 1)


def test_get_feed_returns_a_candidate_and_404s_an_unknown_id(
    client: TestClient, session: Session, make_feed: Callable[..., Feed]
) -> None:
    candidate = make_feed(title="Other blog", status=FeedStatus.CANDIDATE)
    session.commit()

    response = client.get(f"/api/feeds/{candidate.id}")

    assert response.status_code == 200
    assert (response.json()["title"], response.json()["status"]) == ("Other blog", "candidate")
    assert client.get("/api/feeds/999").status_code == 404
    assert client.get("/api/feeds/candidates").status_code == 200  # not read as a feed id


def test_following_a_candidate_moves_it_and_its_linked_article_to_followed(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    candidate = make_feed(
        feed_url="https://other.example.com/feed.xml", status=FeedStatus.CANDIDATE
    )
    linked = make_document(
        feed=candidate, source=DocumentSource.LINK, url="https://other.example.com/post"
    )
    session.commit()
    atom = (
        "<?xml version='1.0'?><feed xmlns='http://www.w3.org/2005/Atom'><title>Other</title>"
        "<entry><id>tag:other,1</id><title>Post</title>"
        "<link rel='alternate' href='https://other.example.com/post'/>"
        "<content type='html'>&lt;p&gt;Body&lt;/p&gt;</content></entry></feed>"
    )
    use_feed(client, lambda _: httpx.Response(200, content=atom.encode()))

    response = client.post("/api/feeds", json={"url": candidate.feed_url})

    assert response.status_code == 200
    assert response.json()["status"] == "active"
    assert client.get("/api/feeds/candidates").json() == []
    followed = client.get("/api/documents", params={"followed": True}).json()
    assert [d["id"] for d in followed["items"]] == [linked.id]


def test_graph_returns_followed_and_cited_feeds_and_their_citation_edges(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    followed = make_feed(title="Murat", site_url="https://murat.example.com/")
    candidate = make_feed(title="Other blog", status=FeedStatus.CANDIDATE)
    quiet = make_feed(title="Quiet")
    linked = make_document(feed=candidate, source=DocumentSource.LINK)
    for _ in range(2):
        session.add(
            DocumentLink(
                from_document_id=make_document(feed=followed).id,
                url=linked.url,
                status=LinkStatus.ARTICLE,
                target_document_id=linked.id,
            )
        )
    session.commit()

    response = client.get("/api/feeds/graph")

    assert response.status_code == 200
    body = response.json()
    assert sorted(body["nodes"], key=lambda n: n["id"]) == [
        {
            "id": followed.id,
            "title": "Murat",
            "site_url": "https://murat.example.com/",
            "status": "active",
            "cited": 0,
        },
        {
            "id": candidate.id,
            "title": "Other blog",
            "site_url": candidate.site_url,
            "status": "candidate",
            "cited": 2,
        },
        {
            "id": quiet.id,
            "title": "Quiet",
            "site_url": quiet.site_url,
            "status": "active",
            "cited": 0,
        },
    ]
    assert body["edges"] == [{"source": followed.id, "target": candidate.id, "articles": 2}]
