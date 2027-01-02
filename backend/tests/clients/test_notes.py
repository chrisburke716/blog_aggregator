from pathlib import Path

import pytest

from blog_aggregator.clients.notes import NotesFolder, NotesFolderError


@pytest.fixture
def notes(tmp_path: Path) -> NotesFolder:
    return NotesFolder(tmp_path)


def test_finds_a_note_renamed_with_its_id_kept(notes: NotesFolder, tmp_path: Path) -> None:
    path = tmp_path / "My own name (a1234).md"
    path.touch()
    assert notes.find(1234) == path


def test_finds_a_note_moved_to_a_subfolder(notes: NotesFolder, tmp_path: Path) -> None:
    path = tmp_path / "agents" / "2026" / "Post (a1234).md"
    path.parent.mkdir(parents=True)
    path.touch()
    assert notes.find(1234) == path


@pytest.mark.parametrize("name", ["Post (a1234).md", "Best posts (234).md", "Post (a234) 1.md"])
def test_other_names_dont_match(notes: NotesFolder, tmp_path: Path, name: str) -> None:
    (tmp_path / name).touch()
    assert notes.find(234) is None


def test_notes_in_hidden_folders_dont_count(notes: NotesFolder, tmp_path: Path) -> None:
    (tmp_path / ".trash").mkdir()
    (tmp_path / ".trash" / "Post (a1).md").touch()
    assert notes.find(1) is None


def test_create_never_changes_an_existing_file(notes: NotesFolder, tmp_path: Path) -> None:
    (tmp_path / "Post (a1).md").write_text("mine")
    assert notes.create("Post (a1).md", "new") == tmp_path / "Post (a1).md"
    assert (tmp_path / "Post (a1).md").read_text() == "mine"


def test_a_missing_folder_is_an_error_and_isnt_created(tmp_path: Path) -> None:
    notes = NotesFolder(tmp_path / "gone")
    with pytest.raises(NotesFolderError, match="No such file"):
        notes.find(1)
    with pytest.raises(NotesFolderError):
        notes.create("Post (a1).md", "x")
    assert not (tmp_path / "gone").exists()


def test_an_unreadable_subfolder_is_an_error_not_a_missing_note(
    notes: NotesFolder, tmp_path: Path
) -> None:
    locked = tmp_path / "locked"
    locked.mkdir(mode=0o000)
    try:
        with pytest.raises(NotesFolderError, match="Permission denied"):
            notes.find(1)
    finally:
        locked.chmod(0o700)


@pytest.fixture
def full_disk(monkeypatch: pytest.MonkeyPatch) -> None:
    real_open = Path.open

    def open_full(self: Path, *args: object, **kwargs: object) -> object:
        file = real_open(self, *args, **kwargs)  # type: ignore[call-overload]

        class Full:
            def __enter__(self) -> Full:
                return self

            def __exit__(self, *exc: object) -> None:
                file.close()

            def write(self, data: bytes) -> int:
                file.write(data[:3])
                raise OSError(28, "No space left on device")

        return Full()

    monkeypatch.setattr(Path, "open", open_full)


@pytest.mark.usefixtures("full_disk")
def test_a_failed_write_leaves_no_partial_note(notes: NotesFolder, tmp_path: Path) -> None:
    with pytest.raises(NotesFolderError, match="No space left"):
        notes.create("Post (a1).md", "some text")
    assert list(tmp_path.iterdir()) == []


@pytest.mark.usefixtures("full_disk")
def test_a_failed_cleanup_still_reports_the_write_error(
    notes: NotesFolder, monkeypatch: pytest.MonkeyPatch
) -> None:
    def gone(self: Path, missing_ok: bool = False) -> None:
        raise OSError(5, "Input/output error")

    monkeypatch.setattr(Path, "unlink", gone)
    with pytest.raises(NotesFolderError, match="No space left"):
        notes.create("Post (a1).md", "some text")
