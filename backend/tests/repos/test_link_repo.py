from collections.abc import Callable

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from blog_aggregator.models import Document, DocumentLink, LinkStatus
from blog_aggregator.repos.link import DocumentLinkRepo


def test_deleting_a_document_deletes_its_outgoing_links(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    session.add(
        DocumentLink(from_document_id=doc.id, url="https://a.com/p", status=LinkStatus.PENDING)
    )
    session.commit()

    session.execute(delete(Document).where(Document.id == doc.id))
    session.commit()

    assert session.scalar(select(func.count(DocumentLink.id))) == 0


def test_resolved_returns_the_settled_row_per_url_and_ignores_pending(
    session: Session, make_document: Callable[..., Document]
) -> None:
    a, b, target = make_document(), make_document(), make_document()
    repo = DocumentLinkRepo(session)
    repo.add(DocumentLink(from_document_id=a.id, url="https://n.com/1", status=LinkStatus.PENDING))
    repo.add(
        DocumentLink(
            from_document_id=b.id,
            url="https://n.com/2",
            status=LinkStatus.ARTICLE,
            target_document_id=target.id,
        )
    )
    session.flush()

    got = repo.resolved(["https://n.com/1", "https://n.com/2", "https://n.com/3"])

    assert set(got) == {"https://n.com/2"}
    assert got["https://n.com/2"].status is LinkStatus.ARTICLE
    assert got["https://n.com/2"].target_document_id == target.id


def test_set_status_settles_every_pending_row_with_that_url(
    session: Session, make_document: Callable[..., Document]
) -> None:
    a, b, target = make_document(), make_document(), make_document()
    repo = DocumentLinkRepo(session)
    for doc in (a, b):
        repo.add(
            DocumentLink(from_document_id=doc.id, url="https://n.com/1", status=LinkStatus.PENDING)
        )
    repo.add(DocumentLink(from_document_id=a.id, url="https://n.com/2", status=LinkStatus.PENDING))
    session.flush()
    assert repo.pending_urls() == ["https://n.com/1", "https://n.com/2"]

    repo.set_status("https://n.com/1", LinkStatus.ARTICLE, target.id)
    session.flush()

    rows = session.scalars(select(DocumentLink).where(DocumentLink.url == "https://n.com/1")).all()
    assert [(r.status, r.target_document_id) for r in rows] == [(LinkStatus.ARTICLE, target.id)] * 2
    assert repo.pending_urls() == ["https://n.com/2"]
