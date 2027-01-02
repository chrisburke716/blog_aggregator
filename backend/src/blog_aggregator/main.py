import logging
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import timedelta

from fastapi import FastAPI

from blog_aggregator.api.routers import documents, feeds, health, labels
from blog_aggregator.clients.decisions import decision_client
from blog_aggregator.clients.feed import FeedClient, default_http_client
from blog_aggregator.clients.notes import NotesFolder
from blog_aggregator.config import Settings, get_settings
from blog_aggregator.db import create_db_engine, create_session_factory
from blog_aggregator.logging_setup import configure_logging
from blog_aggregator.services.polling import poll_feeds

log = logging.getLogger(__name__)


def create_app(settings: Settings | None = None, feed_client: FeedClient | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.log_level, settings.log_dir)
        engine = create_db_engine(settings.database_url)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        app.state.feed_client = feed_client or FeedClient(default_http_client())
        app.state.notes_folder = NotesFolder(settings.notes_dir) if settings.notes_dir else None
        stop = threading.Event()
        poller = None
        decisions = decision_client(settings)
        if decisions is None:
            log.warning("BLOG_AGG_OPENAI_API_KEY is not set: topic scoring is off")
        if settings.poll_feeds:
            # Daemon, so a slow feed doesn't block shutdown.
            poller = app.state.poller = threading.Thread(
                target=poll_feeds,
                args=(
                    app.state.session_factory,
                    app.state.feed_client,
                    timedelta(minutes=settings.poll_interval_minutes),
                    stop,
                    decisions,
                ),
                name="feed-poller",
                daemon=True,
            )
            poller.start()
        yield
        stop.set()
        if poller is not None:
            poller.join(timeout=1)
        # Closing under a running poll fails every remaining feed; exit reclaims it.
        if poller is None or not poller.is_alive():
            app.state.feed_client.close()
            if decisions is not None:
                decisions.close()
        engine.dispose()

    app = FastAPI(title="Blog Aggregator", lifespan=lifespan)
    app.include_router(health.router, prefix="/api")
    app.include_router(feeds.router, prefix="/api")
    app.include_router(documents.router, prefix="/api")
    app.include_router(labels.router, prefix="/api")
    return app
