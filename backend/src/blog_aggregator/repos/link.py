from collections.abc import Collection

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from blog_aggregator.models import DocumentLink, LinkStatus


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
        # Only pending rows: a settled row for the same URL (an own-site skip, a known article)
        # was decided by its linking article and stays.
        self._session.execute(
            update(DocumentLink)
            .where(DocumentLink.url == url, DocumentLink.status == LinkStatus.PENDING)
            .values(status=status, target_document_id=target_document_id)
        )
