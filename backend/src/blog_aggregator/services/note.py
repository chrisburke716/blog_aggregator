import re
from urllib.parse import quote

import yaml
from sqlalchemy.orm import Session

from blog_aggregator.clients.notes import NotesFolder, NotesFolderError
from blog_aggregator.models import Document
from blog_aggregator.repos.document import DocumentRepo
from blog_aggregator.services.document import DocumentNotFoundError

__all__ = ["NoteService", "NotesFolderError"]

# Main's frontend, even from a worktree: notes outlive the worktree they were created in.
_APP_URL = "http://localhost:5173/articles/{}"

# Invalid in file names, or in Obsidian's links to them.
_UNSAFE = re.compile(r'[\x00-\x1f\x7f-\x9f/\\:#^\[\]|?*"<>]')
_MAX_TITLE_BYTES = 100


class NoteService:
    def __init__(self, session: Session, notes: NotesFolder | None) -> None:
        self._repo = DocumentRepo(session)
        self._notes = notes

    def open_note(self, document_id: int) -> str:
        """Find the article's note, or create it, and return the link that opens it in Obsidian."""
        document = self._repo.get(document_id)
        if document is None:
            raise DocumentNotFoundError(document_id)
        if self._notes is None:
            raise NotesFolderError(
                "The notes folder isn't set: add BLOG_AGG_NOTES_DIR to backend/.env and restart"
            )
        path = self._notes.find(document_id) or self._notes.create(
            _file_name(document), _front_matter(document)
        )
        return f"obsidian://open?path={quote(str(path), safe='')}"


def _file_name(document: Document) -> str:
    title = " ".join(_UNSAFE.sub(" ", document.title or "").split()).lstrip(". ")
    # File systems limit names in bytes, so an emoji title runs out sooner.
    title = title.encode()[:_MAX_TITLE_BYTES].decode(errors="ignore").rstrip()
    return f"{title or 'Untitled'} (a{document.id}).md"


def _front_matter(document: Document) -> str:
    properties = {
        "title": document.title,
        "author": document.author,
        "published": document.published_at and document.published_at.date(),
        "url": document.url,
        "app": _APP_URL.format(document.id),
        "article_id": document.id,
    }
    text = yaml.safe_dump(
        {name: value for name, value in properties.items() if value},
        allow_unicode=True,
        sort_keys=False,
        width=float("inf"),
    )
    return f"---\n{text}---\n"
