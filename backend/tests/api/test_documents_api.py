from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import quote

from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from blog_aggregator.config import Settings
from blog_aggregator.main import create_app
from blog_aggregator.models import (
    ContentStatus,
    Document,
    DocumentLink,
    DocumentSource,
    Feed,
    FeedStatus,
    LinkStatus,
    Rater,
    Rating,
    Triage,
)
from blog_aggregator.repos.rating import PromptRepo, RatingRepo
from blog_aggregator.services.topics import load_topics

CONTENT_FIELDS = {"content_html", "content_raw_html", "content_text"}


def test_list_returns_summaries_and_total_without_content(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    feed = make_feed(title="Murat")
    doc = make_document(
        feed=feed,
        title="A post",
        published_at=datetime(2026, 3, 1, tzinfo=UTC),
        content_html="<p>x</p>",
    )
    session.commit()

    response = client.get("/api/documents")

    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    (item,) = body["items"]
    assert item["id"] == doc.id
    assert item["feed_id"] == feed.id
    assert item["feed_title"] == "Murat"
    assert item["title"] == "A post"
    assert item["published_at"] == "2026-03-01T00:00:00Z"
    assert not CONTENT_FIELDS & item.keys()


def test_list_filters_by_feed_and_pages(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    feed = make_feed()
    for _ in range(3):
        make_document(feed=feed)
    make_document()
    session.commit()

    body = client.get("/api/documents", params={"feed_id": feed.id, "limit": 2, "offset": 2}).json()

    assert body["total"] == 3
    assert len(body["items"]) == 1


def test_list_rejects_out_of_range_limit(client: TestClient) -> None:
    assert client.get("/api/documents", params={"limit": 0}).status_code == 422
    assert client.get("/api/documents", params={"limit": 201}).status_code == 422
    assert client.get("/api/documents", params={"offset": -1}).status_code == 422


def test_detail_returns_sanitized_content_only(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    doc = make_document(
        feed=make_feed(title="Murat"),
        content_html="<p>safe</p>",
        content_raw_html="<script>x</script>",
        content_text="safe",
    )
    session.commit()

    response = client.get(f"/api/documents/{doc.id}")

    assert response.status_code == 200
    body = response.json()
    assert body["content_html"] == "<p>safe</p>"
    assert body["feed_title"] == "Murat"
    assert "content_raw_html" not in body
    assert "content_text" not in body


def test_detail_unknown_id_is_404(client: TestClient) -> None:
    assert client.get("/api/documents/9999").status_code == 404


def test_feedless_document_lists_with_no_feed_title(client: TestClient, session: Session) -> None:
    session.add(
        Document(
            source=DocumentSource.LINK,
            dedupe_key="link-1",
            url="https://elsewhere.example.com/post",
            content_status=ContentStatus.FULL,
        )
    )
    session.commit()

    (item,) = client.get("/api/documents").json()["items"]

    assert item["feed_id"] is None
    assert item["feed_title"] is None


def test_sort_by_priority_puts_highest_first_and_unscored_last(
    client: TestClient, session: Session, make_document: Callable[..., Document]
) -> None:
    unscored = make_document(published_at=datetime(2026, 3, 5, tzinfo=UTC))
    low = make_document(published_at=datetime(2026, 3, 4, tzinfo=UTC), priority=0.2)
    high_old = make_document(published_at=datetime(2026, 3, 1, tzinfo=UTC), priority=0.9)
    high_new = make_document(published_at=datetime(2026, 3, 3, tzinfo=UTC), priority=0.9)
    session.commit()

    by_priority = client.get("/api/documents", params={"sort": "priority"}).json()["items"]
    default = client.get("/api/documents").json()["items"]

    assert [i["id"] for i in by_priority] == [high_new.id, high_old.id, low.id, unscored.id]
    assert [i["priority"] for i in by_priority] == [0.9, 0.9, 0.2, None]
    assert [i["id"] for i in default] == [unscored.id, low.id, high_new.id, high_old.id]


def test_an_unknown_sort_is_rejected(client: TestClient) -> None:
    assert client.get("/api/documents", params={"sort": "random"}).status_code == 422


def test_detail_shows_the_latest_score_per_current_topic(
    client: TestClient, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document(priority=0.7)
    topic = load_topics()[0]
    ratings, prompts = RatingRepo(session), PromptRepo(session)
    prompts.ensure(topic.prompt_hash, topic.dimension, topic.instructions)
    for dimension, score in [
        (topic.dimension, 0.1),
        (topic.dimension, 0.7),
        ("relevance:gone", 0.99),
    ]:
        ratings.add(
            Rating(
                document_id=doc.id,
                dimension=dimension,
                score=score,
                scale="prob",
                rater=Rater.LLM,
                model="gpt-6-luna",
            )
        )
    session.commit()

    body = client.get(f"/api/documents/{doc.id}").json()

    assert body["priority"] == 0.7
    (score,) = body["scores"]
    assert (score["topic"], score["name"], score["score"], score["model"]) == (
        topic.key,
        topic.name,
        0.7,
        "gpt-6-luna",
    )
    assert score["scored_at"].endswith("Z")


def test_list_items_carry_their_top_topic(
    client: TestClient, session: Session, make_document: Callable[..., Document]
) -> None:
    scored = make_document(published_at=datetime(2026, 3, 2, tzinfo=UTC), priority=0.7)
    unscored = make_document(published_at=datetime(2026, 3, 1, tzinfo=UTC))
    topic = load_topics()[0]
    PromptRepo(session).ensure(topic.prompt_hash, topic.dimension, topic.instructions)
    RatingRepo(session).add(
        Rating(
            document_id=scored.id,
            dimension=topic.dimension,
            score=0.7,
            scale="prob",
            rater=Rater.LLM,
            model="gpt-6-luna",
        )
    )
    session.commit()

    first, second = client.get("/api/documents").json()["items"]

    assert first["id"] == scored.id
    assert (first["top_topic"]["name"], first["top_topic"]["score"]) == (topic.name, 0.7)
    assert second["id"] == unscored.id
    assert second["top_topic"] is None
    assert "top_topic" not in client.get(f"/api/documents/{scored.id}").json()


def test_an_action_returns_the_updated_summary(
    client: TestClient, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    session.commit()

    response = client.post(f"/api/documents/{doc.id}/save")

    assert response.status_code == 200
    body = response.json()
    assert (body["id"], body["triage"], body["done_at"]) == (doc.id, "saved", None)
    assert body["triaged_at"] is not None
    assert "opened_at" not in body


def test_a_disallowed_move_is_409_naming_it(
    client: TestClient, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    doc.triage = Triage.DISMISSED
    session.commit()

    response = client.post(f"/api/documents/{doc.id}/save")

    assert response.status_code == 409
    assert response.json() == {"detail": "Can't save a dismissed article"}


def test_an_action_on_a_missing_document_is_404(client: TestClient) -> None:
    assert client.post("/api/documents/999/done").status_code == 404


def test_an_unknown_action_is_rejected(
    client: TestClient, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    session.commit()

    assert client.post(f"/api/documents/{doc.id}/archive").status_code == 422


def test_reading_a_document_does_not_mark_it_opened(
    client: TestClient, session: Session, make_document: Callable[..., Document]
) -> None:
    doc = make_document()
    session.commit()

    client.get(f"/api/documents/{doc.id}")

    session.refresh(doc)
    assert doc.opened_at is None
    assert client.post(f"/api/documents/{doc.id}/opened").status_code == 200
    session.refresh(doc)
    assert doc.opened_at is not None


def test_view_filters_select_suggestions_queue_and_done(
    client: TestClient, session: Session, make_document: Callable[..., Document]
) -> None:
    def at(month: int) -> datetime:
        return datetime(2026, month, 1, tzinfo=UTC)

    suggestion = make_document(priority=0.5)
    make_document()  # unscored: not a suggestion
    queued_old = make_document(triage=Triage.SAVED, triaged_at=at(1))
    queued_new = make_document(triage=Triage.SAVED, triaged_at=at(2))
    done_saved = make_document(priority=0.5, triage=Triage.SAVED, triaged_at=at(3), done_at=at(4))
    done_dismissed = make_document(triage=Triage.DISMISSED, triaged_at=at(3), done_at=at(5))
    session.commit()

    def get(**params: str) -> dict[str, object]:
        response = client.get("/api/documents", params=params)
        assert response.status_code == 200
        body = response.json()
        return {"ids": [i["id"] for i in body["items"]], "total": body["total"]}

    suggestions = get(triage="new", done="false", scored="true", sort="priority")
    queue = get(triage="saved", done="false", sort="triaged")
    done = get(done="true", sort="done")

    assert suggestions == {"ids": [suggestion.id], "total": 1}
    assert queue == {"ids": [queued_new.id, queued_old.id], "total": 2}
    assert done == {"ids": [done_dismissed.id, done_saved.id], "total": 2}
    assert get()["total"] == 6


def test_an_unknown_triage_filter_is_rejected(client: TestClient) -> None:
    assert client.get("/api/documents", params={"triage": "archived"}).status_code == 422


def test_list_items_and_detail_carry_their_feed_status(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    followed = make_document(feed=make_feed(status=FeedStatus.ACTIVE))
    linked = make_document(feed=make_feed(status=FeedStatus.CANDIDATE), source=DocumentSource.LINK)
    session.commit()

    items = client.get("/api/documents").json()["items"]
    detail = client.get(f"/api/documents/{linked.id}").json()

    assert {i["id"]: i["feed_status"] for i in items} == {
        followed.id: "active",
        linked.id: "candidate",
    }
    assert detail["feed_status"] == "candidate"


def test_followed_filter_leaves_linked_articles_out_of_items_and_total(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    followed = make_document(feed=make_feed())
    make_document(feed=make_feed(status=FeedStatus.CANDIDATE), source=DocumentSource.LINK)
    session.commit()

    body = client.get("/api/documents", params={"followed": True}).json()

    assert [i["id"] for i in body["items"]] == [followed.id]
    assert body["total"] == 1


def test_suggestions_and_a_candidates_page_include_its_linked_articles(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    candidate = make_feed(status=FeedStatus.CANDIDATE)
    linked = make_document(feed=candidate, source=DocumentSource.LINK, priority=0.8)
    make_document(feed=make_feed())
    session.commit()

    suggestions = client.get(
        "/api/documents", params={"triage": "new", "done": False, "scored": True}
    ).json()
    page = client.get("/api/documents", params={"feed_id": candidate.id}).json()

    assert [i["id"] for i in suggestions["items"]] == [linked.id]
    assert [i["id"] for i in page["items"]] == [linked.id]


def test_detail_lists_links_out_and_in_as_summaries(
    client: TestClient,
    session: Session,
    make_feed: Callable[..., Feed],
    make_document: Callable[..., Document],
) -> None:
    citing = make_document(feed=make_feed(title="Murat"))
    candidate = make_feed(title="Other blog", status=FeedStatus.CANDIDATE)
    linked = make_document(feed=candidate, source=DocumentSource.LINK, title="Linked")
    session.add(
        DocumentLink(
            from_document_id=citing.id,
            url=linked.url,
            status=LinkStatus.ARTICLE,
            target_document_id=linked.id,
        )
    )
    lonely = make_document()
    session.commit()

    out = client.get(f"/api/documents/{citing.id}").json()
    back = client.get(f"/api/documents/{linked.id}").json()
    none = client.get(f"/api/documents/{lonely.id}").json()

    (link,) = out["links"]
    assert (link["id"], link["title"], link["feed_title"], link["feed_status"]) == (
        linked.id,
        "Linked",
        "Other blog",
        "candidate",
    )
    assert not CONTENT_FIELDS & link.keys()
    assert out["linked_from"] == []
    assert [d["id"] for d in back["linked_from"]] == [citing.id]
    assert (none["links"], none["linked_from"]) == ([], [])


def test_open_note_creates_it_and_returns_the_link(
    settings: Settings,
    engine: Engine,
    tmp_path: Path,
    session: Session,
    make_document: Callable[..., Document],
) -> None:
    folder = tmp_path / "notes"
    folder.mkdir()
    doc = make_document(title="Post")
    session.commit()

    with TestClient(create_app(settings.model_copy(update={"notes_dir": folder}))) as client:
        response = client.post(f"/api/documents/{doc.id}/note")

    assert response.status_code == 200
    note = folder / f"Post (a{doc.id}).md"
    assert response.json() == {"obsidian_url": f"obsidian://open?path={quote(str(note), safe='')}"}
    assert note.is_file()


def test_open_note_for_an_unknown_article_is_404(client: TestClient) -> None:
    assert client.post("/api/documents/999/note").status_code == 404


def test_open_note_without_a_usable_folder_is_503(
    client: TestClient,
    settings: Settings,
    engine: Engine,
    tmp_path: Path,
    session: Session,
    make_document: Callable[..., Document],
) -> None:
    doc = make_document()
    session.commit()

    unset = client.post(f"/api/documents/{doc.id}/note")
    assert unset.status_code == 503
    assert "BLOG_AGG_NOTES_DIR" in unset.json()["detail"]

    missing_dir = settings.model_copy(update={"notes_dir": tmp_path / "gone"})
    with TestClient(create_app(missing_dir)) as broken:
        missing = broken.post(f"/api/documents/{doc.id}/note")
    assert missing.status_code == 503
    assert "No such file" in missing.json()["detail"]
