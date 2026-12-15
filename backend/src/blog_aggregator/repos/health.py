from sqlalchemy import text
from sqlalchemy.orm import Session


class HealthRepo:
    def __init__(self, session: Session) -> None:
        self._session = session

    def ping(self) -> bool:
        return self._session.execute(text("SELECT 1")).scalar_one() == 1
