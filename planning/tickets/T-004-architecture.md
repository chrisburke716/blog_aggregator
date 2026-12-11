---
id: T-004
title: Architecture doc + data model v0
milestone: M0
status: review
blocked_by: [T-002]
---

## Goal
Short `docs/architecture.md` that CLAUDE.md can point to.

## Contents
- Layering: FE → API (FastAPI routers) → Service (business logic, LLM calls) → Repo (DB access only) → DB
- Repo layout (backend/, frontend/, planning/, docs/)
- Dependency direction rules (e.g. routers never touch repos directly; repos never call LLMs)
- Data model v0 — only what M2–M3 need: `feed`, `document`. Sketch (not build) `rating`, `suggestion`, `feedback`
  so v0 doesn't paint us into a corner — "db dependent, don't over-plan"
- Ingestion flow (fetch → parse → dedupe → extract → store)
- Config & secrets handling (.env, never committed)

## Acceptance
- [ ] docs/architecture.md exists and is ≤ ~2 pages
- [ ] Data model v0 reviewed by me
