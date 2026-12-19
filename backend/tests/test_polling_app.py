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


def test_polling_refreshes_stale_feeds_at_startup(
    settings: Settings, session: Session, make_feed: Callable[..., Feed]
) -> None:
    feed = make_feed()
    session.commit()
    calls: list[str] = []
    app = create_app(settings.model_copy(update={"poll_feeds": True}), counting_client(calls))

    with TestClient(app):
        pass
    app.state.poller.join(timeout=5)  # shutdown stops it after the first tick

    assert calls[0] == feed.feed_url  # then its backfill: murat is a Blogger feed
    session.refresh(feed)
    assert feed.last_fetch_status == "ok"


def test_no_fetch_when_polling_is_off(
    settings: Settings, session: Session, make_feed: Callable[..., Feed]
) -> None:
    make_feed()
    session.commit()
    calls: list[str] = []

    with TestClient(create_app(settings, counting_client(calls))):
        pass

    assert calls == []
