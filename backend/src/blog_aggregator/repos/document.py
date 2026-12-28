from collections.abc import Collection
from datetime import datetime
from enum import StrEnum

from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session, contains_eager, undefer

from blog_aggregator.models import Document, DocumentSource, Feed, FeedStatus, Triage


class DocumentSort(StrEnum):
    NEWEST = "newest"
    PRIORITY = "priority"
    TRIAGED = "triaged"
    DONE = "done"


def _filtered[*Ts](
    query: Select[*Ts],
    feed_id: int | None,
    exclude_feed_status: FeedStatus,
    triage: Triage | None,
    done: bool | None,
    scored: bool | None,
    followed: bool | None,
) -> Select[*Ts]:
    # Outer join: feedless documents (M7) have no feed and are never excluded.
    query = query.outerjoin(Feed, Document.feed_id == Feed.id).where(
        Feed.status.is_distinct_from(exclude_feed_status)
    )
    if feed_id is not None:
        query = query.where(Document.feed_id == feed_id)
    if followed is not None:
        query = query.where(
            Feed.status.is_distinct_from(FeedStatus.CANDIDATE)  # a feedless document counts
            if followed
            else Feed.status == FeedStatus.CANDIDATE
        )
    if triage is not None:
        query = query.where(Document.triage == triage)
    if done is not None:
        query = query.where(Document.done_at.is_not(None) if done else Document.done_at.is_(None))
    if scored is not None:
        query = query.where(
            Document.priority.is_not(None) if scored else Document.priority.is_(None)
        )
    return query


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

    def find_by_url(
        self,
        url: str,
        *,
        feed_id: int | None = None,
        sources: Collection[DocumentSource] | None = None,
    ) -> Document | None:
        """A document whose URL normalizes to `url` (normalized), in any feed unless `feed_id`."""
        # shortcut: matches only the stored URL with or without a trailing slash, not other
        # normalize_url differences (host case, fragment); store a normalized URL column if that
        # misses real duplicates.
        query = select(Document).where(Document.url.in_([url, url + "/"]))
        if feed_id is not None:
            query = query.where(Document.feed_id == feed_id)
        if sources is not None:
            query = query.where(Document.source.in_(sources))
        # url isn't unique within a feed (site-URL stubs): the first match is enough.
        return self._session.scalar(query.order_by(Document.id).limit(1))

    def urls(self, feed_id: int) -> list[str]:
        return list(self._session.scalars(select(Document.url).where(Document.feed_id == feed_id)))

    def urls_on_host(self, host: str) -> list[str]:
        """URLs of every document on `host` or `www.host`, in any feed or none."""
        patterns = [f"%://{h}/%" for h in (host, f"www.{host}")] + [
            f"%://{h}" for h in (host, f"www.{host}")
        ]
        return list(
            self._session.scalars(
                select(Document.url).where(or_(*(Document.url.like(p) for p in patterns)))
            )
        )

    def pending_link_extraction(self, since: datetime) -> list[Document]:
        """Active feeds' articles published on or after `since` whose links aren't extracted yet.

        `source=link` documents of an active feed count too: once a feed is followed, all its
        articles are first order. Candidate feeds' articles never do, so links don't chain.
        """
        query = (
            select(Document)
            .join(Feed, Document.feed_id == Feed.id)
            .where(
                Feed.status == FeedStatus.ACTIVE,
                Document.published_at >= since,
                Document.content_html.is_not(None),
                Document.links_extracted_at.is_(None),
            )
            .options(undefer(Document.content_html))
            .order_by(Document.id)
        )
        return list(self._session.scalars(query))

    def list_page(
        self,
        feed_id: int | None,
        limit: int,
        offset: int,
        *,
        exclude_feed_status: FeedStatus,
        sort: DocumentSort = DocumentSort.NEWEST,
        triage: Triage | None = None,
        done: bool | None = None,
        scored: bool | None = None,
        followed: bool | None = None,
    ) -> list[Document]:
        newest = (
            func.coalesce(Document.published_at, Document.created_at).desc(),
            Document.id.desc(),
        )
        first = {
            DocumentSort.NEWEST: (),
            DocumentSort.PRIORITY: (Document.priority.desc().nulls_last(),),
            DocumentSort.TRIAGED: (Document.triaged_at.desc().nulls_last(),),
            DocumentSort.DONE: (Document.done_at.desc().nulls_last(),),
        }[sort]
        query = (
            _filtered(
                select(Document), feed_id, exclude_feed_status, triage, done, scored, followed
            )
            .options(contains_eager(Document.feed))
            .order_by(*first, *newest)
        )
        # shortcut: offset pages shift when new documents arrive between loads; use a keyset cursor
        # on (sort key, id) if the UI pages while ingestion runs.
        return list(self._session.scalars(query.limit(limit).offset(offset)))

    def count(
        self,
        feed_id: int | None,
        *,
        exclude_feed_status: FeedStatus,
        triage: Triage | None = None,
        done: bool | None = None,
        scored: bool | None = None,
        followed: bool | None = None,
    ) -> int:
        query = _filtered(
            select(func.count(Document.id)),
            feed_id,
            exclude_feed_status,
            triage,
            done,
            scored,
            followed,
        )
        return self._session.scalar(query) or 0
