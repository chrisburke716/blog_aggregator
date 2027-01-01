#!/usr/bin/env python3
"""Print open tickets: in progress (in any worktree), ready to start, and blocked."""

import json
import re
import subprocess
from pathlib import Path

CLOSED = {"done", "dropped"}


def git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def read_tickets(root: Path) -> dict[str, dict[str, str]]:
    tickets = {}
    for path in sorted(root.glob("planning/tickets/T-*.md")):
        front_matter = path.read_text().split("---\n", 2)[1]
        ticket = dict(line.split(": ", 1) for line in front_matter.splitlines() if ": " in line)
        if ticket["title"].startswith('"'):
            ticket["title"] = json.loads(ticket["title"])
        tickets[ticket["id"]] = ticket
    return tickets


def main() -> None:
    root = Path(git("rev-parse", "--show-toplevel").strip())
    tickets = read_tickets(root)

    # A ticket's status changes on its own branch, so a started one still says "todo" here.
    worktrees = re.findall(r"^worktree (.+)\nHEAD .+\nbranch refs/heads/(.+)$", git("worktree", "list", "--porcelain"), re.M)
    for path, branch in worktrees:
        if Path(path) == root:
            continue
        for tid, theirs in read_tickets(Path(path)).items():
            if theirs["status"] != "todo" and tickets.get(tid, {"status": "todo"})["status"] == "todo":
                tickets[tid] = theirs | {"branch": branch}

    # Resolved questions are struck through in the tracker. A ticket finished on an unmerged branch isn't closed.
    closed = set(re.findall(r"^\| ([QD]-\d+) \| ~~", (root / "planning/TRACKER.md").read_text(), re.M))
    closed |= {tid for tid, t in tickets.items() if t["status"] in CLOSED and "branch" not in t}
    waiting = {
        tid: [b for b in re.findall(r"[TQD]-\d+", t["blocked_by"]) if b not in closed]
        for tid, t in tickets.items()
        if tid not in closed
    }

    groups: dict[str, list[str]] = {"IN PROGRESS": [], "READY": [], "BLOCKED": []}
    for tid, blockers in waiting.items():
        ticket = tickets[tid]
        unblocks = [other for other, needs in waiting.items() if tid in needs]
        notes = []
        if "branch" in ticket or ticket["status"] not in ("todo", "blocked"):
            group = "IN PROGRESS"
            notes.append(ticket["status"] + (f" on {ticket['branch']}" if "branch" in ticket else ""))
        else:
            group = "BLOCKED" if blockers or ticket["status"] == "blocked" else "READY"
        if blockers:
            notes.append("waiting on " + ", ".join(blockers))
        if unblocks:
            notes.append("unblocks " + ", ".join(unblocks))
        groups[group].append(f"  {tid}  {ticket['milestone']:<4} {ticket['title']:<62} {'; '.join(notes)}".rstrip())

    for name, lines in groups.items():
        if lines:
            print(f"{name} ({len(lines)})", *lines, "", sep="\n")


if __name__ == "__main__":
    main()
