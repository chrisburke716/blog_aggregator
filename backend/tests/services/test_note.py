from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any
from urllib.parse import unquote

import pytest
import yaml
from sqlalchemy.orm import Session

from blog_aggregator.clients.notes import NotesFolder, NotesFolderError
from blog_aggregator.models import Document
from blog_aggregator.services.document import DocumentNotFoundError
from blog_aggregator.services.note import NoteService

LINK = "obsidian://open?path="


@pytest.fixture
def service(session: Session, tmp_path: Path) -> NoteService:
    folder = tmp_path / "my notes & more"
    folder.mkdir()
    return NoteService(session, NotesFolder(folder))


def opened(service: NoteService, document: Document) -> Path:
    return Path(unquote(service.open_note(document.id).removeprefix(LINK)))


def properties(note: Path) -> dict[str, Any]:
    _, front_matter, body = note.read_text(encoding="utf-8").split("---\n")
    assert body == ""
    return yaml.safe_load(front_matter)


def test_a_new_note_has_the_articles_properties(
    service: NoteService, make_document: Callable[..., Document]
) -> None:
    doc = make_document(
        title="How to build an agent",
        author="Hamel",
        published_at=datetime(2026, 3, 1, 23, tzinfo=UTC),
        url="https://example.com/agent",
    )
    note = opened(service, doc)
    assert note.name == f"How to build an agent (a{doc.id}).md"
    assert properties(note) == {
        "title": "How to build an agent",
        "author": "Hamel",
        "published": date(2026, 3, 1),
        "url": "https://example.com/agent",
        "app": f"http://localhost:5173/articles/{doc.id}",
        "article_id": doc.id,
    }


def test_unknown_properties_are_left_out(
    service: NoteService, make_document: Callable[..., Document]
) -> None:
    doc = make_document(title=None, author=None, published_at=None)
    note = opened(service, doc)
    assert note.name == f"Untitled (a{doc.id}).md"
    assert properties(note).keys() == {"url", "app", "article_id"}


def test_opening_again_returns_the_same_note_unchanged(
    service: NoteService, make_document: Callable[..., Document]
) -> None:
    doc = make_document(title="Post")
    note = opened(service, doc)
    note.write_text("what I wrote")
    moved = note.with_name(f"Renamed (a{doc.id}).md")
    note.rename(moved)
    assert opened(service, doc) == moved
    assert moved.read_text() == "what I wrote"
    assert list(moved.parent.iterdir()) == [moved]


def test_articles_with_the_same_title_get_their_own_notes(
    service: NoteService, make_document: Callable[..., Document]
) -> None:
    assert opened(service, make_document(title="Links")) != opened(
        service, make_document(title="Links")
    )


@pytest.mark.parametrize(
    ("title", "stem"),
    [
        ("../../x", "x"),
        ("<antirez>", "antirez"),
        ("What? [a|b] #1: C:\\d*", "What a b 1 C d"),
        ("two\nlines\x00", "two lines"),
        ("...", "Untitled"),
        ("a" * 256, "a" * 100),
        ("🧪" * 60, "🧪" * 25),
    ],
)
def test_titles_become_valid_file_names_in_the_folder(
    service: NoteService,
    make_document: Callable[..., Document],
    tmp_path: Path,
    title: str,
    stem: str,
) -> None:
    doc = make_document(title=title)
    note = opened(service, doc)
    assert note == tmp_path / "my notes & more" / f"{stem} (a{doc.id}).md"
    assert note.is_file()


@pytest.mark.parametrize(
    "title", ['a: "b" #c', "two\nlines", "- [x] 'q' 🧪 é", "2026-01-01", "---"]
)
def test_titles_read_back_unchanged_from_the_properties(
    service: NoteService, make_document: Callable[..., Document], title: str
) -> None:
    note = opened(service, make_document(title=title))
    front_matter = note.read_text(encoding="utf-8").removeprefix("---\n").removesuffix("---\n")
    assert yaml.safe_load(front_matter)["title"] == title


def test_the_link_encodes_the_whole_path(
    service: NoteService, make_document: Callable[..., Document], tmp_path: Path
) -> None:
    link = service.open_note(make_document(title="Q & A é").id)
    encoded = link.removeprefix(LINK)
    assert link.startswith(LINK)
    assert not set(encoded) & set("/ &+é")
    assert unquote(encoded).startswith(str(tmp_path))


def test_unknown_article_and_unset_folder_are_errors(
    session: Session, service: NoteService, make_document: Callable[..., Document]
) -> None:
    with pytest.raises(DocumentNotFoundError):
        service.open_note(999)
    with pytest.raises(NotesFolderError, match="BLOG_AGG_NOTES_DIR"):
        NoteService(session, None).open_note(make_document().id)
