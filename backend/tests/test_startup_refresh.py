from collections.abc import Callable
from pathlib import Path

import httpx2 as httpx
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.config import Settings
from blog_aggregator.main import create_app
from blog_aggregator.models import Feed

MURAT = (Path(__file__).parent / "fixtures" / "feeds" / "murat_atom.xml").read_bytes()


def counting_client(calls: list[str]) -> FeedClient:
    def handle(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return httpx.Response(200, content=MURAT)

    return FeedClient(httpx.Client(transport=httpx.MockTransport(handle)))


def test_startup_refreshes_stale_feeds_when_enabled(
    settings: Settings, session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    session.commit()
    calls: list[str] = []
    app = create_app(
        settings.model_copy(update={"refresh_on_startup": True}), counting_client(calls)
    )

    with TestClient(app):
        app.state.startup_refresh.join(timeout=5)

    assert calls == [feed.feed_url]
    session.refresh(feed)
    assert feed.last_fetch_status == "ok"


def test_startup_makes_no_fetch_when_disabled(
    settings: Settings, session: Session, make_feed: Callable[..., Feed]
) -> None:
    make_feed()
    session.commit()
    calls: list[str] = []

    with TestClient(create_app(settings, counting_client(calls))):
        pass

    assert calls == []
