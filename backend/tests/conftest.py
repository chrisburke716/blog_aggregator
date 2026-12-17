from collections.abc import Callable, Iterator
from itertools import count
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from blog_aggregator.config import Settings
from blog_aggregator.db import create_db_engine, create_session_factory
from blog_aggregator.main import create_app
from blog_aggregator.models import Base, ContentStatus, Document, DocumentSource, Feed


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        database_url=f"sqlite:///{tmp_path / 'test.db'}",
        log_dir=tmp_path / "logs",
        refresh_on_startup=False,
    )


@pytest.fixture
def engine(settings: Settings) -> Iterator[Engine]:
    engine = create_db_engine(settings.database_url)
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with create_session_factory(engine)() as session:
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
