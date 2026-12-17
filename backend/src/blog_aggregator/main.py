import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from blog_aggregator.api.routers import documents, feeds, health
from blog_aggregator.clients.feed import FeedClient, default_http_client
from blog_aggregator.config import Settings, get_settings
from blog_aggregator.db import create_db_engine, create_session_factory
from blog_aggregator.logging_setup import configure_logging
from blog_aggregator.services.ingestion import refresh_stale_feeds


def create_app(settings: Settings | None = None, feed_client: FeedClient | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.log_level, settings.log_dir)
        engine = create_db_engine(settings.database_url)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        app.state.feed_client = feed_client or FeedClient(default_http_client())
        if settings.refresh_on_startup:
            # A thread, so the API serves at once; daemon, so a slow feed doesn't block shutdown.
            app.state.startup_refresh = threading.Thread(
                target=refresh_stale_feeds,
                args=(app.state.session_factory, app.state.feed_client),
                name="startup-refresh",
                daemon=True,
            )
            app.state.startup_refresh.start()
        yield
        startup = getattr(app.state, "startup_refresh", None)
        # Closing under a running startup refresh fails every remaining feed; exit reclaims it.
        if startup is None or not startup.is_alive():
            app.state.feed_client.close()
        engine.dispose()

    app = FastAPI(title="Blog Aggregator", lifespan=lifespan)
    app.include_router(health.router, prefix="/api")
    app.include_router(feeds.router, prefix="/api")
    app.include_router(documents.router, prefix="/api")
    return app
