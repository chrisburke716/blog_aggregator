"""Reference tests: one per layer, showing the testing pattern for each."""

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from blog_aggregator.api.deps import get_health_service
from blog_aggregator.repos.health import HealthRepo
from blog_aggregator.services.health import HealthService


# Repo layer: real temporary SQLite database, no mocks.
def test_repo_ping(session: Session) -> None:
    assert HealthRepo(session).ping()


def test_sqlite_pragmas_applied_on_connect(session: Session) -> None:
    def pragma(name: str) -> object:
        return session.execute(text(f"PRAGMA {name}")).scalar_one()

    assert pragma("journal_mode") == "wal"
    assert pragma("foreign_keys") == 1
    assert pragma("busy_timeout") == 5000


# Service layer: business logic with a fake collaborator.
class _BrokenRepo(HealthRepo):
    def __init__(self) -> None:
        pass

    def ping(self) -> bool:
        raise OperationalError("SELECT 1", {}, Exception("db down"))


def test_service_reports_unhealthy_when_db_fails() -> None:
    status = HealthService(_BrokenRepo()).check()
    assert status.ok is False
    assert status.database is False


# API layer: full app over a temp database.
def test_api_health(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"ok": True, "database": True}


def test_api_health_returns_503_when_unhealthy(client: TestClient) -> None:
    client.app.dependency_overrides[get_health_service] = lambda: HealthService(_BrokenRepo())  # type: ignore[attr-defined]
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json() == {"ok": False, "database": False}
