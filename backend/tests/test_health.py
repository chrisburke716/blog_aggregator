"""Reference tests: one per layer, showing the testing pattern for each."""

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from blog_aggregator.repos.health import HealthRepo
from blog_aggregator.services.health import HealthService


# Repo layer: real temporary SQLite database, no mocks.
def test_repo_ping_and_sqlite_pragmas(session: Session) -> None:
    repo = HealthRepo(session)
    assert repo.ping()
    assert repo.sqlite_pragma("journal_mode") == "wal"
    assert repo.sqlite_pragma("foreign_keys") == 1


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
