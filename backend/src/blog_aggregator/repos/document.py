from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, contains_eager

from blog_aggregator.models import Document, Feed, FeedStatus


def _visible[*Ts](query: Select[*Ts], feed_id: int | None) -> Select[*Ts]:
    # Outer join: feedless documents (M7) have no feed and stay visible.
    query = query.outerjoin(Feed, Document.feed_id == Feed.id).where(
        Feed.status.is_distinct_from(FeedStatus.REMOVED)
    )
    return query if feed_id is None else query.where(Document.feed_id == feed_id)


class DocumentRepo:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, document: Document) -> Document:
        self._session.add(document)
        self._session.flush()
        return document

    def get(self, document_id: int) -> Document | None:
        return self._session.get(Document, document_id)

    def get_by_dedupe_key(self, feed_id: int, dedupe_key: str) -> Document | None:
        return self._session.scalar(
            select(Document).where(Document.feed_id == feed_id, Document.dedupe_key == dedupe_key)
        )

    def get_by_url(self, feed_id: int, url: str) -> Document | None:
        # url isn't unique within a feed (site-URL stubs): the first match is enough.
        return self._session.scalar(
            select(Document)
            .where(Document.feed_id == feed_id, Document.url == url)
            .order_by(Document.id)
            .limit(1)
        )

    def list_visible(self, feed_id: int | None, limit: int, offset: int) -> list[Document]:
        """Newest first, hiding documents of removed feeds."""
        query = (
            _visible(select(Document), feed_id)
            .options(contains_eager(Document.feed))
            .order_by(
                func.coalesce(Document.published_at, Document.created_at).desc(), Document.id.desc()
            )
        )
        return list(self._session.scalars(query.limit(limit).offset(offset)))

    def count_visible(self, feed_id: int | None) -> int:
        return self._session.scalar(_visible(select(func.count(Document.id)), feed_id)) or 0
