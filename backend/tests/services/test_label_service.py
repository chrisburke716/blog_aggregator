from collections.abc import Callable

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from blog_aggregator.models import Document, Rater, Rating, Triage
from blog_aggregator.services.document import DocumentNotFoundError
from blog_aggregator.services.label import LabelService
from blog_aggregator.services.topics import Topic

TOPICS = [
    Topic("llm_evals", "LLM evals", "", "hash-e"),
    Topic("agents", "Building agents", "", "hash-a"),
]


@pytest.fixture
def service(session: Session) -> LabelService:
    return LabelService(session, TOPICS)


def _labels(service: LabelService, doc: Document) -> list[tuple[str, str, bool]]:
    return [(label.key, label.name, label.applies) for label in service.for_document(doc.id)]


@pytest.mark.parametrize("typed", ["LLM evals", " llm  EVALS ", "llm_evals"])
def test_a_label_matching_a_topics_name_or_key_is_that_topic(
    service: LabelService, make_document: Callable[..., Document], typed: str
) -> None:
    doc = make_document()

    service.set(doc.id, typed, True)

    assert _labels(service, doc) == [("llm_evals", "LLM evals", True)]


def test_a_topic_whose_name_differs_from_its_key_is_matched_by_name(
    service: LabelService, make_document: Callable[..., Document]
) -> None:
    doc = make_document()

    service.set(doc.id, "building agents", True)

    assert _labels(service, doc) == [("agents", "Building agents", True)]


def test_another_spelling_of_my_label_reuses_the_first_one(
    service: LabelService, make_document: Callable[..., Document]
) -> None:
    first, second = make_document(), make_document()

    service.set(first.id, "Formal  Methods", True)
    service.set(second.id, " formal methods", True)

    assert _labels(service, second) == [("formal_methods", "Formal Methods", True)]
    assert [c.name for c in service.choices() if not c.is_topic] == ["Formal Methods"]


def test_labels_differing_in_punctuation_stay_separate(
    service: LabelService, make_document: Callable[..., Document]
) -> None:
    doc = make_document()

    service.set(doc.id, "C++", True)
    service.set(doc.id, "C", True)

    assert [name for _, name, _ in _labels(service, doc)] == ["C", "C++"]


def test_changing_my_mind_updates_the_one_row(
    service: LabelService, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()

    service.set(doc.id, "LLM evals", True)
    before = service.for_document(doc.id)[0].labelled_at
    service.set(doc.id, "LLM evals", False)

    (row,) = session.scalars(select(Rating)).all()
    assert (row.dimension, row.score, row.scale, row.rater) == (
        "relevance:llm_evals",
        0,
        "binary",
        Rater.USER,
    )
    assert _labels(service, doc) == [("llm_evals", "LLM evals", False)]
    assert service.for_document(doc.id)[0].labelled_at > before


def test_clearing_removes_only_my_rating_and_can_be_repeated(
    service: LabelService, session: Session, make_document: Callable[..., Document]
) -> None:
    doc, other = make_document(), make_document()
    session.add(
        Rating(
            document_id=doc.id,
            dimension="relevance:llm_evals",
            score=0.7,
            scale="prob",
            rater=Rater.LLM,
        )
    )
    service.set(doc.id, "LLM evals", True)
    service.set(other.id, "LLM evals", True)

    service.set(doc.id, "LLM evals", None)
    service.set(doc.id, "LLM evals", None)

    assert _labels(service, doc) == []
    assert _labels(service, other) == [("llm_evals", "LLM evals", True)]
    llm = session.scalars(select(Rating).where(Rating.rater == Rater.LLM)).all()
    assert [r.score for r in llm] == [0.7]


def test_labelling_is_committed_and_leaves_priority_and_triage_alone(
    service: LabelService, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(priority=0.4)

    service.set(doc.id, "LLM evals", True)
    session.rollback()

    session.refresh(doc)
    assert _labels(service, doc) == [("llm_evals", "LLM evals", True)]
    assert (doc.priority, doc.triage) == (0.4, Triage.NEW)


def test_labelling_an_unknown_article_raises_not_found(service: LabelService) -> None:
    with pytest.raises(DocumentNotFoundError):
        service.set(999, "LLM evals", True)


def test_choices_are_all_topics_then_labels_in_use_by_name(
    service: LabelService, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    for label in ("zig", "Compilers", "Dropped"):
        service.set(doc.id, label, True)
    service.set(doc.id, "LLM evals", True)
    service.set(doc.id, "Dropped", None)
    service.set(doc.id, "Never applied", False)

    assert [(c.name, c.is_topic) for c in service.choices()] == [
        ("LLM evals", True),
        ("Building agents", True),
        ("Compilers", False),
        ("zig", False),
    ]


def test_a_topic_removed_from_the_file_stays_as_my_label(
    service: LabelService, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    service.set(doc.id, "building agents", True)

    later = LabelService(session, TOPICS[:1])

    assert _labels(later, doc) == [("agents", "Building agents", True)]
    assert [(c.key, c.is_topic) for c in later.choices()] == [
        ("llm_evals", True),
        ("agents", False),
    ]


def test_a_label_left_by_a_removed_topic_is_still_matched_by_name(
    service: LabelService, session: Session, make_document: Callable[..., Document]
) -> None:
    doc, other = make_document(), make_document()
    service.set(doc.id, "building agents", True)
    later = LabelService(session, TOPICS[:1])

    later.set(other.id, "Building agents", True)
    later.set(doc.id, "Building agents", None)

    assert _labels(later, other) == [("agents", "Building agents", True)]
    assert _labels(later, doc) == []


def test_my_label_can_be_cleared_after_a_topic_takes_its_name(
    service: LabelService, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    LabelService(session, TOPICS[:1]).set(doc.id, "building agents", True)
    assert [key for key, _, _ in _labels(service, doc)] == ["building_agents"]

    service.set(doc.id, "building_agents", None)

    assert _labels(service, doc) == []


def test_a_label_has_one_name_everywhere_after_its_topic_was_renamed_and_removed(
    service: LabelService, session: Session, make_document: Callable[..., Document]
) -> None:
    first, second = make_document(), make_document()
    service.set(first.id, "agents", True)
    renamed = LabelService(session, [Topic("agents", "Agent building", "", "hash-a")])
    renamed.set(second.id, "agents", False)

    later = LabelService(session, [])

    assert [c.name for c in later.choices()] == ["Agent building"]
    assert _labels(later, first) == [("agents", "Agent building", True)]
    assert _labels(later, second) == [("agents", "Agent building", False)]
