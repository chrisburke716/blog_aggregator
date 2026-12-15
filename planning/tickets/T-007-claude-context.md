---
id: T-007
title: "Claude context: CLAUDE.md + frontend skills"
milestone: M1
status: todo
blocked_by: [T-004]
---

## Scope
- Root `CLAUDE.md`: stack, layout, commands, layering rules, link to architecture doc, testing doc + tracker,
  ticket workflow, PR workflow (branch per ticket, `/multi-review` for review, then `/merge-check` before merge;
  a hook enforces merge-check)
- Frontend skill(s): React/MUI/TanStack Query conventions, component structure, data-fetching patterns, testing — the
  strongest guardrails go here since this is my weaker area
- Backend conventions (could live in CLAUDE.md unless it grows)
- How Claude should update tickets/tracker when working

## Out of scope (for now)
Agent-orchestrated SDLC (plan → implement → review → test → human approval → merge). Grow it from lessons learned
per ticket; keep a "lessons" section in each ticket to feed that.

## Acceptance
- [ ] CLAUDE.md + at least one FE skill committed
