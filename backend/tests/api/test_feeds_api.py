from collections.abc import Callable
from pathlib import Path

import httpx2 as httpx
from fastapi.testclient import TestClient
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from blog_aggregator.api.deps import get_feed_client
from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.models import Document, Feed, FeedStatus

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
