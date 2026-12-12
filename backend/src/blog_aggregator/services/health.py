from dataclasses import dataclass

from sqlalchemy.exc import SQLAlchemyError

from blog_aggregator.repos.health import HealthRepo


@dataclass(frozen=True)
class HealthStatus:
    ok: bool
    database: bool


class HealthService:
    def __init__(self, repo: HealthRepo) -> None:
        self._repo = repo

    def check(self) -> HealthStatus:
        try:
            db_ok = self._repo.ping()
        except SQLAlchemyError:
            db_ok = False
        return HealthStatus(ok=db_ok, database=db_ok)
