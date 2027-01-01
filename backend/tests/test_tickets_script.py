"""scripts/tickets.py (`make tickets`)."""

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]


def git(cwd: Path, *args: str) -> None:
    identity = ("-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false")
    subprocess.run(["git", *identity, *args], cwd=cwd, check=True, capture_output=True)


def write_ticket(repo: Path, tid: str, status: str, blocked_by: str = "") -> None:
    (repo / f"planning/tickets/{tid}-x.md").write_text(
        f'---\nid: {tid}\ntitle: "Title \\"{tid}\\""\nmilestone: M1\nstatus: {status}\n'
        f"blocked_by: [{blocked_by}]\n---\n\nstatus: body text, not front matter\n"
    )


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    repo = tmp_path / "main"
    (repo / "planning/tickets").mkdir(parents=True)
    (repo / "planning/TRACKER.md").write_text(
        "| Q-01 | ~~Old?~~ **Resolved** |\n| Q-02 | Open? |\n"
    )
    write_ticket(repo, "T-001", "done")
    write_ticket(repo, "T-002", "todo", "T-001, Q-01")
    write_ticket(repo, "T-003", "todo", "T-002, Q-02")
    git(repo, "init", "-b", "main")
    git(repo, "add", ".")
    git(repo, "commit", "-m", "init")
    git(repo, "worktree", "add", "-b", "t-002-x", str(tmp_path / "wt"))
    return repo


def tickets(repo: Path) -> dict[str, list[str]]:
    out = subprocess.run(
        [sys.executable, ROOT / "scripts/tickets.py"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout
    groups: dict[str, list[str]] = {}
    for line in out.splitlines():
        if line.startswith("  "):
            groups[list(groups)[-1]].append(line.strip())
        elif line:
            groups[line.split(" (")[0]] = []
    return groups


def test_tickets_are_ready_once_every_blocker_is_closed(repo: Path) -> None:
    groups = tickets(repo)
    assert list(groups) == ["READY", "BLOCKED"]
    [ready], [blocked] = groups["READY"], groups["BLOCKED"]
    assert ready.startswith("T-002") and 'Title "T-002"' in ready and "unblocks T-003" in ready
    assert blocked.startswith("T-003") and "waiting on T-002, Q-02" in blocked


def test_ticket_started_in_another_worktree_shows_as_in_progress(repo: Path) -> None:
    write_ticket(repo.parent / "wt", "T-002", "in-progress", "T-001")
    groups = tickets(repo)
    assert list(groups) == ["IN PROGRESS", "BLOCKED"]
    assert "in-progress on t-002-x" in groups["IN PROGRESS"][0]


def test_stale_worktree_does_not_reopen_a_done_ticket(repo: Path) -> None:
    write_ticket(repo.parent / "wt", "T-001", "in-progress")
    assert "IN PROGRESS" not in tickets(repo)
