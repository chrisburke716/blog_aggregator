from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from blog_aggregator.models import Document, DocumentSource, Feed, FeedStatus, Rater, Rating
from blog_aggregator.repos.rating import PromptRepo, RatingRepo

CUTOFF = datetime(2022, 11, 1, tzinfo=UTC)
RECENT = datetime(2026, 12, 1, tzinfo=UTC)
CURRENT = {"relevance:a": "hash-a2", "relevance:b": "hash-b1"}


@pytest.fixture
def prompts(session: Session) -> None:
    repo = PromptRepo(session)
    for h, name in [
        ("hash-a1", "relevance:a"),
        ("hash-a2", "relevance:a"),
        ("hash-b1", "relevance:b"),
    ]:
        repo.ensure(h, name, "template")


def _rate(
    session: Session, doc: Document, dimension: str, score: float, prompt_hash: str
) -> Rating:
    return RatingRepo(session).add(
        Rating(
            document_id=doc.id,
            dimension=dimension,
            score=score,
            scale="prob",
            rater=Rater.LLM,
            model="m",
            prompt_hash=prompt_hash,
        )
    )


def _ids(docs: list[Document]) -> set[int]:
    return {d.id for d in docs}


@pytest.mark.usefixtures("prompts")
def test_rating_again_keeps_history_and_latest_is_the_newest_row(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(published_at=RECENT)
    _rate(session, doc, "relevance:a", 0.2, "hash-a2")
    _rate(session, doc, "relevance:a", 0.9, "hash-a1")
    _rate(session, doc, "relevance:b", 0.4, "hash-b1")

    latest = RatingRepo(session).latest(doc.id)

    assert session.query(Rating).count() == 3
    assert {d: (r.score, r.prompt_hash) for d, r in latest.items()} == {
        "relevance:a": (0.9, "hash-a1"),
        "relevance:b": (0.4, "hash-b1"),
    }


@pytest.mark.usefixtures("prompts")
def test_needing_lists_documents_missing_any_current_dimension(
    session: Session, make_document: Callable[..., Document]
) -> None:
    unscored = make_document(published_at=RECENT)
    half = make_document(published_at=RECENT)
    _rate(session, half, "relevance:a", 0.5, "hash-a2")
    done = make_document(published_at=RECENT)
    _rate(session, done, "relevance:a", 0.5, "hash-a2")
    _rate(session, done, "relevance:b", 0.5, "hash-b1")

    needing = RatingRepo(session).needing(CURRENT, since=CUTOFF)

    assert _ids(needing) == {unscored.id, half.id}


@pytest.mark.usefixtures("prompts")
def test_outdated_also_lists_documents_whose_latest_rating_has_an_old_hash(
    session: Session, make_document: Callable[..., Document]
) -> None:
    old = make_document(published_at=RECENT)
    _rate(session, old, "relevance:a", 0.5, "hash-a1")
    _rate(session, old, "relevance:b", 0.5, "hash-b1")
    rescored = make_document(published_at=RECENT)
    _rate(session, rescored, "relevance:a", 0.5, "hash-a1")
    _rate(session, rescored, "relevance:a", 0.5, "hash-a2")
    _rate(session, rescored, "relevance:b", 0.5, "hash-b1")

    repo = RatingRepo(session)

    assert _ids(repo.needing(CURRENT, since=CUTOFF)) == set()
    assert _ids(repo.needing(CURRENT, since=CUTOFF, outdated=True)) == {old.id}


def test_needing_honors_since_and_skips_undated_and_removed_feeds(
    session: Session, make_document: Callable[..., Document], make_feed: Callable[..., Feed]
) -> None:
    recent = make_document(published_at=RECENT)
    make_document(published_at=datetime(2020, 1, 1, tzinfo=UTC))
    make_document(published_at=None)
    make_document(feed=make_feed(status=FeedStatus.REMOVED), published_at=RECENT)

    assert _ids(RatingRepo(session).needing(CURRENT, since=CUTOFF)) == {recent.id}


def test_needing_with_no_since_includes_old_and_undated(
    session: Session, make_document: Callable[..., Document]
) -> None:
    old = make_document(published_at=datetime(2020, 1, 1, tzinfo=UTC))
    undated = make_document(published_at=None)

    assert _ids(RatingRepo(session).needing(CURRENT, since=None)) == {old.id, undated.id}


def test_ensure_prompt_is_idempotent(session: Session) -> None:
    repo = PromptRepo(session)
    repo.ensure("h1", "relevance:a", "t")
    repo.ensure("h1", "relevance:a", "t")
    session.flush()

    assert repo.get("h1") is not None


@pytest.mark.usefixtures("prompts")
def test_latest_by_document_can_be_limited_to_some_documents(
    session: Session, make_document: Callable[..., Document]
) -> None:
    asked, other = make_document(), make_document()
    _rate(session, asked, "relevance:a", 0.2, "hash-a1")
    _rate(session, asked, "relevance:a", 0.6, "hash-a2")
    _rate(session, asked, "relevance:b", 0.4, "hash-b1")
    _rate(session, other, "relevance:a", 0.9, "hash-a2")

    latest = RatingRepo(session).latest_by_document(["relevance:a"], document_ids=[asked.id])

    assert {doc: {d: r.score for d, r in rs.items()} for doc, rs in latest.items()} == {
        asked.id: {"relevance:a": 0.6}
    }


def test_needing_with_since_still_includes_linked_articles_of_any_date(
    session: Session, make_document: Callable[..., Document]
) -> None:
    old_link = make_document(
        source=DocumentSource.LINK, published_at=datetime(2019, 1, 1, tzinfo=UTC)
    )
    undated_link = make_document(source=DocumentSource.LINK, published_at=None)
    make_document(published_at=datetime(2019, 1, 1, tzinfo=UTC))

    assert _ids(RatingRepo(session).needing(CURRENT, since=CUTOFF)) == {
        old_link.id,
        undated_link.id,
    }


def _label(session: Session, doc: Document, dimension: str, score: float) -> None:
    RatingRepo(session).add(
        Rating(
            document_id=doc.id, dimension=dimension, score=score, scale="binary", rater=Rater.USER
        )
    )


@pytest.mark.usefixtures("prompts")
def test_latest_ignores_a_newer_user_rating(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    _rate(session, doc, "relevance:a", 0.9, "hash-a2")
    _label(session, doc, "relevance:a", 0)

    assert {d: r.score for d, r in RatingRepo(session).latest(doc.id).items()} == {
        "relevance:a": 0.9
    }


@pytest.mark.usefixtures("prompts")
def test_latest_by_document_ignores_a_newer_user_rating(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    _rate(session, doc, "relevance:a", 0.9, "hash-a2")
    _label(session, doc, "relevance:a", 0)
    _label(session, doc, "relevance:b", 1)

    latest = RatingRepo(session).latest_by_document(["relevance:a", "relevance:b"])

    assert {d: r.score for d, r in latest[doc.id].items()} == {"relevance:a": 0.9}


def test_only_one_user_rating_per_article_and_dimension(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc, other = make_document(), make_document()
    _label(session, doc, "relevance:a", 1)
    _label(session, doc, "relevance:b", 1)
    _label(session, other, "relevance:a", 1)

    with pytest.raises(IntegrityError, match="UNIQUE"):
        _label(session, doc, "relevance:a", 0)
