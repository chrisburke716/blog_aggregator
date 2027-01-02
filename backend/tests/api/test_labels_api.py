from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from blog_aggregator.models import Document, Rater, Rating
from blog_aggregator.services.topics import load_topics


def test_labels_are_set_flipped_and_cleared_beside_the_scores(
    client: TestClient, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    topic = load_topics()[0]
    session.add(
        Rating(
            document_id=doc.id,
            dimension=topic.dimension,
            score=0.7,
            scale="prob",
            rater=Rater.LLM,
        )
    )
    session.commit()
    url = f"/api/documents/{doc.id}"
    before = client.get(url).json()
    assert before["labels"] == []

    for applies in (True, False):
        response = client.put(f"{url}/labels", json={"label": topic.name, "applies": applies})

        assert response.status_code == 200
        (label,) = response.json()
        assert (label["key"], label["name"], label["applies"]) == (topic.key, topic.name, applies)
        assert label["labelled_at"].endswith("Z")
        detail = client.get(url).json()
        assert detail["labels"] == [label]
        assert detail["scores"] == before["scores"]

    cleared = client.put(f"{url}/labels", json={"label": topic.key, "applies": None})

    assert (cleared.status_code, cleared.json()) == (200, [])
    assert client.get(url).json() == before


def test_the_picker_lists_topics_then_my_labels_while_in_use(
    client: TestClient, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    session.commit()
    topics = [{"key": t.key, "name": t.name, "is_topic": True} for t in load_topics()]
    url = f"/api/documents/{doc.id}/labels"

    client.put(url, json={"label": "CI/CD", "applies": True})
    assert client.get("/api/labels").json() == [
        *topics,
        {"key": "ci/cd", "name": "CI/CD", "is_topic": False},
    ]

    client.put(url, json={"label": "ci/cd", "applies": None})
    assert client.get("/api/labels").json() == topics


def test_labelling_an_unknown_article_is_404(client: TestClient) -> None:
    response = client.put("/api/documents/999/labels", json={"label": "x", "applies": True})

    assert response.status_code == 404


@pytest.mark.parametrize(
    "body",
    [
        {"label": "  ", "applies": True},
        {"label": "\x1c", "applies": True},
        {"label": "x" * 51, "applies": True},
        {"label": "x"},
    ],
)
def test_an_invalid_label_is_422(
    client: TestClient,
    session: Session,
    make_document: Callable[..., Document],
    body: dict[str, object],
) -> None:
    doc = make_document()
    session.commit()

    assert client.put(f"/api/documents/{doc.id}/labels", json=body).status_code == 422
