from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from openai import OpenAI
from sqlalchemy import select
from sqlalchemy.orm import Session

from blog_aggregator.clients.decisions import DecisionClient, DecisionError
from blog_aggregator.models import ContentStatus, Document, Rater, Rating
from blog_aggregator.services.scoring import INPUT_CHARS, ScoringService
from blog_aggregator.services.topics import Topic

RECENT = datetime(2026, 12, 1, tzinfo=UTC)
AGENTS = Topic("agents", "Agents", "About agents.", "hash-agents")
EVALS = Topic("evals", "Evals", "About evals.", "hash-evals")
EVALS_V2 = Topic("evals", "Evals", "About LLM evals.", "hash-evals-2")


class FakeDecisions(DecisionClient):
    def __init__(self, scores: dict[str, float], fail_for: str | None = None) -> None:
        super().__init__(OpenAI(api_key="unused"), model="fake-model")
        self.scores = scores
        self.fail_for = fail_for
        self.calls: list[tuple[str, dict[str, str]]] = []

    def predicates(self, text: str, questions: dict[str, str]) -> dict[str, float]:
        self.calls.append((text, questions))
        if self.fail_for and self.fail_for in text:
            raise DecisionError("boom")
        return {k: v for k, v in self.scores.items() if k in questions}


def _service(session: Session, client: FakeDecisions, topics: list[Topic]) -> ScoringService:
    return ScoringService(session, client, topics)


def _ratings(session: Session, doc: Document) -> list[tuple[str, float, str | None]]:
    rows = session.scalars(select(Rating).where(Rating.document_id == doc.id).order_by(Rating.id))
    return [(r.dimension, r.score, r.prompt_hash) for r in rows]


def test_scores_land_as_one_row_per_topic_and_priority_is_their_max(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(published_at=RECENT)
    client = FakeDecisions({"agents": 0.3, "evals": 0.8})

    assert _service(session, client, [AGENTS, EVALS]).score([doc]) == 1

    session.refresh(doc)
    assert _ratings(session, doc) == [
        ("relevance:agents", 0.3, "hash-agents"),
        ("relevance:evals", 0.8, "hash-evals"),
    ]
    assert doc.priority == 0.8
    row = session.scalars(select(Rating)).first()
    assert row is not None
    assert (row.rater, row.scale, row.model) == (Rater.LLM, "prob", "fake-model")
    assert len(client.calls) == 1  # all topics share one call


def test_a_failed_article_is_left_unscored_and_the_others_still_score(
    session: Session, make_document: Callable[..., Document]
) -> None:
    bad = make_document(title="BAD one", published_at=RECENT, priority=0.5)
    good = make_document(title="good one", published_at=RECENT)
    service = _service(session, FakeDecisions({"agents": 0.6}, fail_for="BAD"), [AGENTS])

    assert service.score([bad, good]) == 1

    session.refresh(bad)
    session.refresh(good)
    assert _ratings(session, bad) == []
    assert bad.priority == 0.5
    assert good.priority == 0.6
    assert [d.id for d in service.pending()] == [bad.id]


def test_rescoring_one_topic_keeps_the_others_and_recomputes_priority(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(published_at=RECENT)
    _service(session, FakeDecisions({"agents": 0.3, "evals": 0.9}), [AGENTS, EVALS]).score([doc])

    service = _service(session, FakeDecisions({"evals": 0.1}), [AGENTS, EVALS_V2])
    assert [d.id for d in service.pending(outdated=True)] == [doc.id]
    service.score([doc], topics=[EVALS_V2], outdated=True)

    session.refresh(doc)
    assert _ratings(session, doc)[2:] == [("relevance:evals", 0.1, "hash-evals-2")]
    assert doc.priority == 0.3
    assert service.pending(outdated=True) == []


def test_a_topic_removed_from_the_file_stops_counting_toward_priority(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(published_at=RECENT)
    _service(session, FakeDecisions({"agents": 0.2, "evals": 0.9}), [AGENTS, EVALS]).score([doc])

    client = FakeDecisions({"agents": 0.4})
    _service(session, client, [AGENTS]).score([doc])

    session.refresh(doc)
    assert doc.priority == 0.2
    assert client.calls == []  # agents is already current


def test_pending_skips_articles_before_the_cutoff_and_undated_ones(
    session: Session, make_document: Callable[..., Document]
) -> None:
    recent = make_document(published_at=RECENT)
    make_document(published_at=datetime(2022, 10, 31, tzinfo=UTC))
    make_document(published_at=None)
    service = _service(session, FakeDecisions({"agents": 0.5}), [AGENTS])  # cutoff by default

    assert [d.id for d in service.pending()] == [recent.id]
    assert service.score_pending() == 1


@pytest.mark.parametrize(
    ("overrides", "expected_body"),
    [
        ({"content_text": "x" * (INPUT_CHARS + 50), "excerpt": "ex"}, "x" * INPUT_CHARS),
        (
            {
                "content_text": None,
                "excerpt": "Just the excerpt.",
                "content_status": ContentStatus.STUB,
            },
            "Just the excerpt.",
        ),
        ({"content_text": None, "excerpt": None}, ""),
    ],
)
def test_input_is_the_title_and_the_capped_text_or_the_excerpt(
    session: Session,
    make_document: Callable[..., Document],
    overrides: dict[str, object],
    expected_body: str,
) -> None:
    doc = make_document(title="A title", published_at=RECENT, **overrides)
    client = FakeDecisions({"agents": 0.5})

    _service(session, client, [AGENTS]).score([doc])

    assert client.calls[0][0] == f"A title\n\n{expected_body}".rstrip()


def test_an_article_missing_one_topic_is_asked_only_that_topic(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(published_at=RECENT)
    _service(session, FakeDecisions({"agents": 0.3}), [AGENTS]).score([doc])
    client = FakeDecisions({"agents": 0.3, "evals": 0.6})

    _service(session, client, [AGENTS, EVALS]).score_pending()

    assert [set(q) for _, q in client.calls] == [{"evals"}]
    assert len(_ratings(session, doc)) == 2


def test_a_refused_topic_is_asked_again_alone_without_duplicating_the_others(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(published_at=RECENT)
    client = FakeDecisions({"agents": 0.3})  # "evals" refused
    service = _service(session, client, [AGENTS, EVALS])

    service.score_pending()
    service.score_pending()

    assert [set(q) for _, q in client.calls] == [{"agents", "evals"}, {"evals"}]
    assert _ratings(session, doc) == [("relevance:agents", 0.3, "hash-agents")]


def test_outdated_asks_only_the_topics_with_an_old_prompt(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(published_at=RECENT)
    _service(session, FakeDecisions({"agents": 0.3, "evals": 0.9}), [AGENTS, EVALS]).score([doc])
    client = FakeDecisions({"agents": 0.3, "evals": 0.1})
    service = _service(session, client, [AGENTS, EVALS_V2])

    service.score(service.pending(outdated=True), outdated=True)

    assert [set(q) for _, q in client.calls] == [{"evals"}]


def test_refresh_priorities_drops_a_removed_topic_without_calling_the_api(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(published_at=RECENT)
    _service(session, FakeDecisions({"agents": 0.2, "evals": 0.9}), [AGENTS, EVALS]).score([doc])
    client = FakeDecisions({})

    assert _service(session, client, [AGENTS]).refresh_priorities() == 1

    session.refresh(doc)
    assert doc.priority == 0.2
    assert client.calls == []


def _label(session: Session, doc: Document, topic: Topic, score: float) -> None:
    session.add(
        Rating(
            document_id=doc.id,
            dimension=topic.dimension,
            score=score,
            scale="binary",
            rater=Rater.USER,
        )
    )
    session.commit()


def test_a_topic_i_labelled_is_still_scored_by_the_llm(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(published_at=RECENT)
    _label(session, doc, AGENTS, 1)
    client = FakeDecisions({"agents": 0.3})

    assert _service(session, client, [AGENTS]).score_pending() == 1

    session.refresh(doc)
    assert len(client.calls) == 1
    assert doc.priority == 0.3


def test_a_wrong_topic_mark_does_not_change_priority(
    session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(published_at=RECENT)
    service = _service(session, FakeDecisions({"agents": 0.8}), [AGENTS])
    service.score([doc])
    _label(session, doc, AGENTS, 0)

    assert service.refresh_priorities() == 0
    service.score([doc])

    session.refresh(doc)
    assert doc.priority == 0.8
