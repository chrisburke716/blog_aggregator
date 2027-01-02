from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from functools import cached_property
from itertools import count
from pathlib import Path
from typing import Any

import httpx2 as httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session, sessionmaker

from blog_aggregator.clients.feed import FeedClient
from blog_aggregator.config import Settings
from blog_aggregator.db import create_db_engine, create_session_factory
from blog_aggregator.main import create_app
from blog_aggregator.models import Base, ContentStatus, Document, DocumentSource, Feed


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        log_dir=tmp_path / "logs",
        poll_feeds=False,
        openai_api_key=None,  # never the real key from backend/.env
        notes_dir=None,  # never the real vault
    )


@pytest.fixture
def engine(settings: Settings) -> Iterator[Engine]:
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session_factory(engine: Engine) -> sessionmaker[Session]:
    return create_session_factory(engine)


@pytest.fixture
def session(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    with session_factory() as session:
        yield session


@pytest.fixture
def client(settings: Settings, engine: Engine) -> Iterator[TestClient]:
    with TestClient(create_app(settings)) as client:
        yield client


# Data builders: valid rows with unique defaults; pass overrides for what the test cares about.


@pytest.fixture
def make_feed(session: Session) -> Callable[..., Feed]:
    n = count(1)

    def make(**overrides: Any) -> Feed:
        i = next(n)
        feed = Feed(**{"feed_url": f"https://blog{i}.example.com/feed.xml", **overrides})
        session.add(feed)
        session.flush()
        return feed

    return make


@pytest.fixture
def make_document(session: Session, make_feed: Callable[..., Feed]) -> Callable[..., Document]:
    n = count(1)

    def make(feed: Feed | None = None, **overrides: Any) -> Document:
        i = next(n)
        doc = Document(
            **{
                "feed": feed if feed is not None else make_feed(),
                "source": DocumentSource.FEED,
                "dedupe_key": f"guid-{i}",
                "url": f"https://example.com/post-{i}",
                "content_status": ContentStatus.FULL,
                **overrides,
            }
        )
        session.add(doc)
        session.flush()
        return doc

    return make


BloggerHandler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture
def blogger_archive() -> Callable[..., BloggerHandler]:
    """A fake Blogger feed with `total` posts, paged by start-index/max-results like the real one.

    Requests whose start-index is in `fail_at` get a 503; `seen` collects requested start-indexes.
    """

    def make(
        total: int, fail_at: set[int] | None = None, seen: list[int] | None = None
    ) -> BloggerHandler:
        def handle(request: httpx.Request) -> httpx.Response:
            start = int(request.url.params.get("start-index", "1"))
            size = int(request.url.params.get("max-results", "25"))
            if seen is not None:
                seen.append(start)
            if start in (fail_at or set()):
                return httpx.Response(503)
            entries = "".join(
                f"<entry><id>tag:blogger.com,1999:blog-1.post-{i}</id>"
                f"<published>2020-01-01T00:00:00Z</published><title>Post {i}</title>"
                f"<link rel='alternate' href='https://x.blogspot.com/p/{i}.html'/>"
                f"<content type='html'>&lt;p&gt;Body {i}&lt;/p&gt;</content></entry>"
                for i in range(start, min(start + size, total + 1))
            )
            body = (
                "<?xml version='1.0' encoding='UTF-8'?><feed xmlns='http://www.w3.org/2005/Atom'>"
                "<id>tag:blogger.com,1999:blog-1</id><title>X</title>"
                "<link rel='alternate' href='https://x.blogspot.com/'/>"
                f"<generator version='7.00' uri='http://www.blogger.com'>Blogger</generator>{entries}"
                "</feed>"
            )
            return httpx.Response(200, content=body.encode())

        return handle

    return make


@dataclass
class FakeWeb:
    """A FeedClient over fake pages: bytes are bodies, a str redirects there, anything else 404s."""

    pages: dict[str, bytes | str]
    requested: list[str] = field(default_factory=list)

    @cached_property
    def client(self) -> FeedClient:
        def handle(request: httpx.Request) -> httpx.Response:
            self.requested.append(str(request.url))
            page = self.pages.get(str(request.url))
            if isinstance(page, str):
                return httpx.Response(301, headers={"Location": page})
            return httpx.Response(200, content=page) if page is not None else httpx.Response(404)

        transport = httpx.MockTransport(handle)
        return FeedClient(httpx.Client(transport=transport, follow_redirects=True))
