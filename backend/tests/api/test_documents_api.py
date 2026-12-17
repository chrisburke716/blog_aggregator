from collections.abc import Callable
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from blog_aggregator.models import ContentStatus, Document, DocumentSource, Feed

CONTENT_FIELDS = {"content_html", "content_raw_html", "content_text"}


def test_list_returns_summaries_and_total_without_content(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    feed = make_feed(title="Murat")
    doc = make_document(
        feed=feed,
        title="A post",
        published_at=datetime(2026, 3, 1, tzinfo=UTC),
        content_html="<p>x</p>",
    )
    session.commit()

    response = client.get("/api/documents")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    (item,) = body["items"]
    assert item["id"] == doc.id
    assert item["feed_id"] == feed.id
    assert item["feed_title"] == "Murat"
    assert item["title"] == "A post"
    assert item["published_at"] == "2026-03-01T00:00:00Z"
    assert not CONTENT_FIELDS & item.keys()


def test_list_filters_by_feed_and_pages(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    feed = make_feed()
    for _ in range(3):
        make_document(feed=feed)
    make_document()
    session.commit()

    body = client.get("/api/documents", params={"feed_id": feed.id, "limit": 2, "offset": 2}).json()

    assert body["total"] == 3
    assert len(body["items"]) == 1


def test_list_rejects_out_of_range_limit(client: TestClient) -> None:
    assert client.get("/api/documents", params={"limit": 0}).status_code == 422
    assert client.get("/api/documents", params={"limit": 201}).status_code == 422
    assert client.get("/api/documents", params={"offset": -1}).status_code == 422


def test_detail_returns_sanitized_content_only(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    doc = make_document(
        feed=make_feed(title="Murat"),
        content_html="<p>safe</p>",
        content_raw_html="<script>x</script>",
        content_text="safe",
    )
    session.commit()

    response = client.get(f"/api/documents/{doc.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["content_html"] == "<p>safe</p>"
    assert body["feed_title"] == "Murat"
    assert "content_raw_html" not in body
    assert "content_text" not in body


def test_detail_unknown_id_is_404(client: TestClient) -> None:
    assert client.get("/api/documents/9999").status_code == 404


def test_feedless_document_lists_with_no_feed_title(client: TestClient, session: Session) -> None:
    session.add(
        Document(
            source=DocumentSource.LINK,
            dedupe_key="link-1",
            url="https://elsewhere.example.com/post",
            content_status=ContentStatus.FULL,
        )
    )
    session.commit()

    (item,) = client.get("/api/documents").json()["items"]

    assert item["feed_id"] is None
    assert item["feed_title"] is None
