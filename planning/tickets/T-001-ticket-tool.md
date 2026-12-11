---
id: T-001
title: Choose ticket / tracking tool
milestone: M0
status: done
blocked_by: []
---

## Goal
Pick where high-level tracking and individual tickets live. Claude must be able to read/write directly.

## Options
| Option | Pros | Cons |
|---|---|---|
| **Markdown in repo** (`planning/`, current v0) | Zero setup; versioned with code; diffable; Claude edits directly; works offline; tickets can hold long design notes | No board view; status queries need grep; no notifications |
| **GitHub Issues + Projects** | `gh` already authenticated; board view; PRs link/close issues; fits the future plan→implement→review→merge loop | Needs a GitHub remote (none yet); long design discussion is awkward in issues; network-dependent |
| Linear / Jira | Rich workflows | Overkill for a solo personal project; extra integration |

## Recommendation
Start with markdown-in-repo (this tracker) through M0–M1, while most items are planning/decisions. Revisit once
there's a GitHub remote and M2 implementation tickets start flowing — at that point GitHub Issues gives PR linkage
for the agent-orchestrated SDLC workflow, and the ticket files here migrate easily (one file → one issue).

## Acceptance
- [ ] Decision recorded in TRACKER decision log
- [ ] If GitHub: remote created, tickets migrated, TRACKER points to the project board
