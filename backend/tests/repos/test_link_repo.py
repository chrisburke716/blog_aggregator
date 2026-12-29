from collections.abc import Callable
from datetime import UTC, datetime

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from blog_aggregator.models import Document, DocumentLink, Feed, FeedStatus, LinkStatus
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


def _link(
    session: Session, source: Document, url: str, target: Document | None, status=LinkStatus.ARTICLE
) -> None:
    session.add(
        DocumentLink(
            from_document_id=source.id,
            url=url,
            status=status,
            target_document_id=target.id if target else None,
        )
    )
    session.flush()


def test_targets_are_article_links_in_link_order_distinct_without_self_or_removed_feeds(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    doc, first, second = make_document(), make_document(), make_document()
    gone = make_document(feed=make_feed(status=FeedStatus.REMOVED))
    _link(session, doc, "https://n.com/2", second)
    _link(session, doc, "https://n.com/1", first)
    _link(session, doc, "https://n.com/2/", second)  # a second URL resolved to the same article
    _link(session, doc, "https://own.com/me", doc)
    _link(session, doc, "https://n.com/gone", gone)
    _link(session, doc, "https://n.com/x", None, LinkStatus.NO_FEED)

    targets = DocumentLinkRepo(session).targets(doc.id, exclude_feed_status=FeedStatus.REMOVED)

    assert [d.id for d in targets] == [second.id, first.id]


def test_sources_are_articles_linking_here_newest_first(
    session: Session, make_feed: Callable[..., Feed], make_document: Callable[..., Document]
) -> None:
    target = make_document()
    old = make_document(published_at=datetime(2024, 1, 1, tzinfo=UTC))
    new = make_document(published_at=datetime(2026, 1, 1, tzinfo=UTC))
    gone = make_document(feed=make_feed(status=FeedStatus.REMOVED))
    pending = make_document()
    for source in (old, new, gone):
        _link(session, source, "https://n.com/t", target)
    _link(session, new, "https://n.com/t/", target)
    _link(session, pending, "https://n.com/t", target, LinkStatus.PENDING)
    _link(session, target, "https://own.com/t", target)

    sources = DocumentLinkRepo(session).sources(target.id, exclude_feed_status=FeedStatus.REMOVED)

    assert [d.id for d in sources] == [new.id, old.id]


def test_link_to_points_every_unresolved_row_with_those_urls_at_the_document(
    session: Session, make_document: Callable[..., Document]
) -> None:
    a, b, other, post = make_document(), make_document(), make_document(), make_document()
    repo = DocumentLinkRepo(session)
    rows = [
        DocumentLink(from_document_id=a.id, url="https://n.com/p", status=LinkStatus.SKIPPED),
        DocumentLink(from_document_id=b.id, url="https://n.com/final", status=LinkStatus.FAILED),
        DocumentLink(
            from_document_id=b.id,
            url="https://n.com/p",
            status=LinkStatus.ARTICLE,
            target_document_id=other.id,
        ),
        DocumentLink(from_document_id=b.id, url="https://n.com/q", status=LinkStatus.SKIPPED),
    ]
    for row in rows:
        repo.add(row)
    session.flush()

    repo.link_to(["https://n.com/p", "https://n.com/final"], post.id)
    session.flush()
    for row in rows:
        session.refresh(row)

    assert [(r.status, r.target_document_id) for r in rows] == [
        (LinkStatus.ARTICLE, post.id),
        (LinkStatus.ARTICLE, post.id),
        (LinkStatus.ARTICLE, other.id),
        (LinkStatus.SKIPPED, None),
    ]


def test_link_to_leaves_a_documents_link_to_itself(
    session: Session, make_document: Callable[..., Document]
) -> None:
    post = make_document(url="https://n.com/p")
    repo = DocumentLinkRepo(session)
    row = DocumentLink(from_document_id=post.id, url="https://n.com/p", status=LinkStatus.SKIPPED)
    repo.add(row)
    session.flush()

    repo.link_to(["https://n.com/p"], post.id)
    session.flush()
    session.refresh(row)

    assert (row.status, row.target_document_id) == (LinkStatus.SKIPPED, None)
