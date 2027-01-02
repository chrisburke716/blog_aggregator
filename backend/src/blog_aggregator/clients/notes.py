import os
from contextlib import suppress
from pathlib import Path


class NotesFolderError(Exception):
    pass


class NotesFolder:
    """Article notes in an Obsidian vault folder, found by file name and never overwritten."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def find(self, document_id: int) -> Path | None:
        # Names only: reading a note that iCloud has offloaded downloads it, about 1 s each.
        # "a": a name of my own ending in a year, "(2026).md", must not match. Kept in step with
        # _file_name in services/note.py.
        suffix = f"(a{document_id}).md"
        try:
            # onerror: os.walk skips unreadable folders by default, which would look like "no note".
            for folder, subfolders, files in os.walk(self._path, onerror=_raise):
                subfolders[:] = sorted(s for s in subfolders if not s.startswith("."))
                for name in sorted(files):
                    if name.endswith(suffix):
                        return Path(folder, name)
        except OSError as exc:
            raise NotesFolderError(f"Can't read the notes folder: {exc.strerror}") from exc
        return None

    def create(self, name: str, text: str) -> Path:
        """Write a new note. A file that already has this name is kept as it is."""
        path = self._path / name
        data = text.encode()
        try:
            file = path.open("xb")
        except FileExistsError:
            return path
        except OSError as exc:
            raise NotesFolderError(f"Can't create the note: {exc.strerror}") from exc
        try:
            with file:
                file.write(data)
        except OSError as exc:
            with suppress(OSError):
                path.unlink(missing_ok=True)
            raise NotesFolderError(f"Can't create the note: {exc.strerror}") from exc
        return path


def _raise(exc: OSError) -> None:
    raise exc
