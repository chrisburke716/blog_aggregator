from collections.abc import Collection
from datetime import datetime

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from blog_aggregator.models import Feed, FeedStatus


class FeedRepo:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, feed: Feed) -> Feed:
        self._session.add(feed)
        self._session.flush()
        return feed

    def get(self, feed_id: int) -> Feed | None:
        return self._session.get(Feed, feed_id)

    def get_by_url(self, feed_url: str) -> Feed | None:
        return self._session.scalar(select(Feed).where(Feed.feed_url == feed_url))

    def list_excluding(self, statuses: Collection[FeedStatus]) -> list[Feed]:
        stmt = select(Feed).where(Feed.status.not_in(statuses)).order_by(Feed.id)
        return list(self._session.scalars(stmt))

    def list_active(self) -> list[Feed]:
        stmt = select(Feed).where(Feed.status == FeedStatus.ACTIVE).order_by(Feed.id)
        return list(self._session.scalars(stmt))

    def list_stale(self, fetched_before: datetime) -> list[Feed]:
        stmt = (
            select(Feed)
            .where(
                Feed.status == FeedStatus.ACTIVE,
                or_(Feed.last_fetched_at.is_(None), Feed.last_fetched_at < fetched_before),
            )
            .order_by(Feed.id)
        )
        return list(self._session.scalars(stmt))
