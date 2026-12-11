---
id: T-002
title: Finalize tech stack
milestone: M0
status: in-progress
blocked_by: [D-01, D-02, D-03, D-04, T-003]
---

## Goal
Lock in the stack for M1–M3. LLM-related choices (D-05..D-07) are deliberately deferred to M4.

## Givens from notes (strong suggestions, not fixed)
- Backend: Python + FastAPI
- Frontend: React + MUI + TanStack Query
- Layering: FE → API → Service → Repo → DB
- Unit tests from the start; Playwright later if needed

## Decisions to make
### D-01 Database
Requirements: free, small, local, handles article-sized text (~up to 100k tokens ≈ 400 KB), flexible schema for ratings.

| | SQLite (+ JSON columns) | MongoDB |
|---|---|---|
| Ops | Single file, nothing to run | Server process / container must be running |
| Flexibility | JSON columns for ratings/metadata; core fields typed | Fully schemaless |
| Large text | Fine (MBs per row OK) | Fine (16 MB doc limit) |
| Search | FTS5 built in | Text indexes |
| Migrations | Needed for core columns (Alembic or simple scripts) | Rarely |
| Backup / portability | Copy one file | mongodump |

Lean: SQLite. The "don't want to migrate to add a field" concern is handled by putting evolving data (scores, labels)
in JSON columns or a key/value-ish `ratings` table, keeping only stable fields as columns.

### D-02 Run model — local processes vs docker-compose
### D-03 Python tooling — uv, ruff, pytest, pyright
### D-04 Libraries — feedparser, trafilatura (pending T-003), DOMPurify, TanStack Router, ORM (SQLAlchemy 2 / SQLModel / raw sqlite3)

## Acceptance
- [ ] Each D-0x answered in the TRACKER decision log
- [ ] Short "Stack" section ready to paste into CLAUDE.md (T-007)

## Progress (2026-12-11)
- D-02: **local processes** ✅
- D-04 data layer: **SQLAlchemy 2 + Alembic**, Pydantic schemas at the API layer ✅
- D-04 FE router: **TanStack Router** ✅
- D-01: open. Question raised: does SQLite + JSON rule out vector search later? Answer: no.
  - `sqlite-vec` extension: `vec0` virtual table, KNN in SQL. Brute force is fast at personal scale
    (~10k articles). Needs a Python whose sqlite3 allows loading extensions (uv-managed Pythons should; verify in T-005).
  - Or: store embeddings as BLOBs and compute cosine similarity in numpy. Trivial at this scale.
  - Or: an embedded vector store (LanceDB/Chroma) next to SQLite.
  - Escape hatch: SQLAlchemy makes a later move to Postgres + pgvector feasible.
- D-03: proposed uv + ruff + pytest + pyright. Awaiting confirmation.
- Remaining libraries (proposed): httpx, feedparser, trafilatura (fallback only), nh3 (server-side HTML
  sanitizing), pydantic-settings, APScheduler (or a simple asyncio loop) for scheduled ingestion.
