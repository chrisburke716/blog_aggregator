from collections.abc import Collection
from datetime import datetime

from sqlalchemy import Row, func, or_, select
from sqlalchemy.orm import Session, aliased

from blog_aggregator.models import Document, DocumentLink, Feed, FeedStatus, LinkStatus, Triage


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

    def candidates_with_counts(self) -> list[Row[Feed, int, int, int]]:
        """Candidate feeds with (articles, saved, cited_by), most saved, then most cited, first.

        cited_by counts distinct followed feeds with an article linking to one of the candidate's.
        """
        articles = (
            select(func.count(Document.id)).where(Document.feed_id == Feed.id).scalar_subquery()
        )
        saved = (
            select(func.count(Document.id))
            .where(Document.feed_id == Feed.id, Document.triage == Triage.SAVED)
            .scalar_subquery()
        )
        target, source, source_feed = aliased(Document), aliased(Document), aliased(Feed)
        cited_by = (
            select(func.count(source.feed_id.distinct()))
            .select_from(DocumentLink)
            .join(target, DocumentLink.target_document_id == target.id)
            .join(source, DocumentLink.from_document_id == source.id)
            .join(source_feed, source.feed_id == source_feed.id)
            .where(
                target.feed_id == Feed.id,
                DocumentLink.status == LinkStatus.ARTICLE,
                source_feed.status.in_([FeedStatus.ACTIVE, FeedStatus.PAUSED]),
            )
            .scalar_subquery()
        )
        counts = articles.label("articles"), saved.label("saved"), cited_by.label("cited")
        n_articles, n_saved, n_cited = counts
        # ordering by the labels, not the subqueries, keeps SQLite from counting each twice
        query = (
            select(Feed, *counts)
            .where(Feed.status == FeedStatus.CANDIDATE)
            .order_by(n_saved.desc(), n_cited.desc(), n_articles.desc(), Feed.id)
        )
        return list(self._session.execute(query))
