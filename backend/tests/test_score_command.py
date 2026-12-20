from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from openai import OpenAI
from sqlalchemy.orm import Session

from blog_aggregator.clients.decisions import DecisionClient
from blog_aggregator.models import Document
from blog_aggregator.score import run
from blog_aggregator.services.scoring import ScoringService
from blog_aggregator.services.topics import Topic

AGENTS = Topic("agents", "Agents", "About agents.", "hash-agents")
EVALS = Topic("evals", "Evals", "About evals.", "hash-evals")
RECENT = datetime(2026, 12, 1, tzinfo=UTC)
OLD = datetime(2020, 1, 1, tzinfo=UTC)


class RecordingDecisions(DecisionClient):
    def __init__(self) -> None:
        super().__init__(OpenAI(api_key="unused"), model="fake-model")
        self.questions: list[set[str]] = []

    def predicates(self, text: str, questions: dict[str, str]) -> dict[str, float]:
        self.questions.append(set(questions))
        return dict.fromkeys(questions, 0.5)


@pytest.fixture
def decisions() -> RecordingDecisions:
    return RecordingDecisions()


@pytest.fixture
def service(session: Session, decisions: RecordingDecisions) -> ScoringService:
    return ScoringService(session, decisions, [AGENTS, EVALS])


def _run(service: ScoringService, *argv: str, answer: bool = True) -> list[str]:
    out: list[str] = []
    run(list(argv), service, confirm=lambda _: answer, out=out.append)
    return out


def test_default_scores_unscored_articles_since_the_cutoff(
    service: ScoringService,
    decisions: RecordingDecisions,
    make_document: Callable[..., Document],
) -> None:
    make_document(published_at=RECENT)
    make_document(published_at=OLD)

    out = _run(service, "--yes")

    assert out[0].startswith("1 article")
    assert decisions.questions == [{"agents", "evals"}]


def test_topic_flag_asks_only_that_topic(
    service: ScoringService,
    decisions: RecordingDecisions,
    make_document: Callable[..., Document],
) -> None:
    make_document(published_at=RECENT)

    _run(service, "--topic", "evals", "--yes")

    assert decisions.questions == [{"evals"}]


def test_pre_cutoff_with_since_includes_older_articles(
    service: ScoringService, make_document: Callable[..., Document]
) -> None:
    make_document(published_at=RECENT)
    make_document(published_at=OLD)

    out = _run(service, "--since", "2019-01-01", "--pre-cutoff", "--yes")

    assert out[0].startswith("2 articles")


def test_since_before_the_cutoff_needs_pre_cutoff(service: ScoringService) -> None:
    with pytest.raises(SystemExit):
        _run(service, "--since", "2019-01-01")


def test_unknown_topic_is_an_error(service: ScoringService) -> None:
    with pytest.raises(SystemExit):
        _run(service, "--topic", "nope")


def test_answering_no_scores_nothing(
    service: ScoringService,
    decisions: RecordingDecisions,
    make_document: Callable[..., Document],
) -> None:
    make_document(published_at=RECENT)

    _run(service, answer=False)

    assert decisions.questions == []


def test_outdated_rescores_articles_scored_with_an_old_prompt(
    session: Session,
    decisions: RecordingDecisions,
    make_document: Callable[..., Document],
) -> None:
    make_document(published_at=RECENT)
    ScoringService(session, decisions, [AGENTS, EVALS]).score_pending()
    edited = Topic("evals", "Evals", "About LLM evals.", "hash-evals-2")
    service = ScoringService(session, decisions, [AGENTS, edited])

    assert _run(service, "--yes")[0].startswith("0 articles")
    assert _run(service, "--outdated", "--yes")[0].startswith("1 article")


def test_pre_cutoff_without_since_includes_undated_articles(
    service: ScoringService, make_document: Callable[..., Document]
) -> None:
    make_document(published_at=RECENT)
    make_document(published_at=None)

    assert _run(service, "--pre-cutoff", "--yes")[0].startswith("2 articles")


def test_estimate_counts_only_the_topics_each_article_is_missing(
    session: Session, decisions: RecordingDecisions, make_document: Callable[..., Document]
) -> None:
    make_document(published_at=RECENT, title="t", content_text="x" * 4000)
    ScoringService(session, decisions, [AGENTS]).score_pending()
    both = ScoringService(session, decisions, [AGENTS, EVALS])

    out = _run(both, answer=False)

    assert "~1,003 input tokens" in out[0]  # (title + 4000 chars + one question) / 4
