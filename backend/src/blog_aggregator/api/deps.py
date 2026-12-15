"""FastAPI dependency wiring: sessions -> repos -> services."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from blog_aggregator.db import session_scope
from blog_aggregator.repos.health import HealthRepo
from blog_aggregator.services.health import HealthService


def get_session(request: Request) -> Iterator[Session]:
    yield from session_scope(request.app.state.session_factory)


SessionDep = Annotated[Session, Depends(get_session)]


def get_health_service(session: SessionDep) -> HealthService:
    return HealthService(HealthRepo(session))


HealthServiceDep = Annotated[HealthService, Depends(get_health_service)]
