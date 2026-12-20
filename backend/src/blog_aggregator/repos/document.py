from enum import StrEnum

from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session, contains_eager

from blog_aggregator.models import Document, Feed, FeedStatus


class DocumentSort(StrEnum):
    NEWEST = "newest"
    PRIORITY = "priority"


def _filtered[*Ts](
    query: Select[*Ts], feed_id: int | None, exclude_feed_status: FeedStatus
) -> Select[*Ts]:
    # Outer join: feedless documents (M7) have no feed and are never excluded.
    query = query.outerjoin(Feed, Document.feed_id == Feed.id).where(
        Feed.status.is_distinct_from(exclude_feed_status)
    )
    return query if feed_id is None else query.where(Document.feed_id == feed_id)


class DocumentRepo:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, document: Document) -> Document:
        self._session.add(document)
        return document  # no flush: it would take SQLite's write lock mid-refresh (see Concurrency)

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

    def list_page(
        self,
        feed_id: int | None,
        limit: int,
        offset: int,
        *,
        exclude_feed_status: FeedStatus,
        sort: DocumentSort = DocumentSort.NEWEST,
    ) -> list[Document]:
        newest = (
            func.coalesce(Document.published_at, Document.created_at).desc(),
            Document.id.desc(),
        )
        order = (
            newest
            if sort == DocumentSort.NEWEST
            else (Document.priority.desc().nulls_last(), *newest)
        )
        query = (
            _filtered(select(Document), feed_id, exclude_feed_status)
            .options(contains_eager(Document.feed))
            .order_by(*order)
        )
        # shortcut: offset pages shift when new documents arrive between loads; use a keyset cursor
        # on (sort key, id) if the UI pages while ingestion runs.
        return list(self._session.scalars(query.limit(limit).offset(offset)))

    def count(self, feed_id: int | None, *, exclude_feed_status: FeedStatus) -> int:
        query = _filtered(select(func.count(Document.id)), feed_id, exclude_feed_status)
        return self._session.scalar(query) or 0
