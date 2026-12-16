from sqlalchemy import select
from sqlalchemy.orm import Session

from blog_aggregator.models import Document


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
