from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from blog_aggregator.api.routers import health
from blog_aggregator.config import Settings, get_settings
from blog_aggregator.db import create_db_engine, create_session_factory
from blog_aggregator.logging_setup import configure_logging


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        configure_logging(settings.log_level, settings.log_dir)
        engine = create_db_engine(settings.database_url)
        app.state.engine = engine
        app.state.session_factory = create_session_factory(engine)
        yield
        engine.dispose()

    app = FastAPI(title="Blog Aggregator", lifespan=lifespan)
    app.include_router(health.router, prefix="/api")
    return app
