from collections.abc import Collection

from sqlalchemy import Select, func, select, update
from sqlalchemy.orm import Session, contains_eager

from blog_aggregator.models import Document, DocumentLink, Feed, FeedStatus, LinkStatus


def _shown(query: Select[Document], exclude_feed_status: FeedStatus) -> Select[Document]:
    return (
        query.outerjoin(Feed, Document.feed_id == Feed.id)
        .where(Feed.status.is_distinct_from(exclude_feed_status))
        .options(contains_eager(Document.feed))
    )


class DocumentLinkRepo:
    def __init__(self, session: Session) -> None:
        self._session = session

    def add(self, link: DocumentLink) -> DocumentLink:
        self._session.add(link)
        return link

    def resolved(self, urls: Collection[str]) -> dict[str, DocumentLink]:
        """A resolved row per URL, for reusing an earlier resolution."""
        # Not `skipped`: an own-site skip depends on the linking article, not the URL.
        unresolved = [LinkStatus.PENDING, LinkStatus.SKIPPED]
        rows = self._session.scalars(
            select(DocumentLink).where(
                DocumentLink.url.in_(urls), DocumentLink.status.not_in(unresolved)
            )
        )
        return {r.url: r for r in rows}

    def pending_urls(self) -> list[str]:
        query = (
            select(DocumentLink.url)
            .where(DocumentLink.status == LinkStatus.PENDING)
            .distinct()
            .order_by(DocumentLink.url)
        )
        return list(self._session.scalars(query))

    def set_status(self, url: str, status: LinkStatus, target_document_id: int | None) -> None:
        # Only pending rows; a URL that became an article repoints the rest through link_to.
        self._session.execute(
            update(DocumentLink)
            .where(DocumentLink.url == url, DocumentLink.status == LinkStatus.PENDING)
            .values(status=status, target_document_id=target_document_id)
        )

    def link_to(self, urls: Collection[str], document_id: int) -> None:
        """Points every non-article row for these URLs at a document stored after they settled."""
        # Not only `skipped`: a row whose URL is now a held article is right whatever it said
        # before, and a skip-list URL can't be one.
        self._session.execute(
            update(DocumentLink)
            .where(
                DocumentLink.url.in_(urls),
                DocumentLink.status != LinkStatus.ARTICLE,
                DocumentLink.from_document_id != document_id,
            )
            .values(status=LinkStatus.ARTICLE, target_document_id=document_id)
        )

    def targets(self, document_id: int, *, exclude_feed_status: FeedStatus) -> list[Document]:
        """Articles this document links to, in the order it first links them."""
        first = (
            select(DocumentLink.target_document_id, func.min(DocumentLink.id).label("first_id"))
            .where(
                DocumentLink.from_document_id == document_id,
                DocumentLink.status == LinkStatus.ARTICLE,
                DocumentLink.target_document_id != document_id,
            )
            .group_by(DocumentLink.target_document_id)
            .subquery()
        )
        query = select(Document).join(first, first.c.target_document_id == Document.id)
        return list(
            self._session.scalars(_shown(query, exclude_feed_status).order_by(first.c.first_id))
        )

    def sources(self, document_id: int, *, exclude_feed_status: FeedStatus) -> list[Document]:
        """Articles linking to this document, newest first."""
        linking = select(DocumentLink.from_document_id).where(
            DocumentLink.target_document_id == document_id,
            DocumentLink.status == LinkStatus.ARTICLE,
        )
        query = select(Document).where(Document.id.in_(linking), Document.id != document_id)
        newest = func.coalesce(Document.published_at, Document.created_at).desc()
        return list(
            self._session.scalars(
                _shown(query, exclude_feed_status).order_by(newest, Document.id.desc())
            )
        )
