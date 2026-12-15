---
id: T-007
title: "Claude context: CLAUDE.md + frontend skills"
milestone: M1
status: in-progress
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

## Implementation notes (2026-12-14)
- `CLAUDE.md`: read-first pointers, stack, commands, backend rules people break most (full detail stays in
  docs/architecture.md), testing summary, PR workflow, tracker upkeep. Backend conventions live here (no
  separate skill).
- `.claude/skills/frontend/SKILL.md`: one skill covering layout, data fetching (query keys + hooks per
  resource, four view states, no fetch-in-effect), components, theme-only styling, article HTML safety
  (DOMPurify in one component), accessibility, routing (filters in search params), testing.
- Choices the skill makes ahead of T-006 (T-006 can overturn them): `openapi-typescript` + `openapi-fetch`
  for the typed client; no global state library; no date library; ESLint with `react-hooks` + `jsx-a11y`.

## Review outcome (multi-review, 2026-12-15)
Fixed: client base URL (schema paths already include `/api`), the example now checks `response.ok` and
throws a real `Error`, DOMPurify hook for link/img attributes, `react/no-danger` named, decision-log row,
architecture.md points to the skill, T-006 "Carried over" list, Lessons step in the CLAUDE.md workflow,
testing section trimmed to what docs/testing.md lacks. Dropped: dark mode and the 375px check (no ticket
asked for them). Skipped: a layout section in CLAUDE.md (it links to architecture.md, which has one).

## Lessons
- Example code in a skill gets copied verbatim; check it against the real app (here the `/api` prefix).
