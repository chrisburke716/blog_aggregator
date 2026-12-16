---
id: T-009
title: RSS → DB ingestion (single feed)
milestone: M2
status: todo
blocked_by: [T-008, Q-08]
---

## Scope
- Ingestion service: fetch feed → parse → dedupe on guid/link → (extract full text if needed, per T-003) → store
- Seed with one feed (murat)
- Trigger: manual refresh endpoint + on startup (Q-08 lean); idempotent re-runs
- Backfill: whatever the feed exposes; deeper backfill (archive crawling) is a separate later ticket

## Acceptance
- [ ] Running ingestion twice creates no duplicates
- [ ] Tests with a fixture feed (no network in unit tests)

## Carried over
- Logging setup per docs/architecture.md#logging: stdlib logging to stdout + rotating `data/logs/app.log`,
  restore the `BLOG_AGG_LOG_LEVEL` setting (removed in T-005 because it was unused).
- Decide httpx vs httpx2 for the feed client (T-005 switched the test dependency to httpx2 because Starlette
  deprecated httpx in TestClient). Record the decision in docs/architecture.md.
- From T-015: a seed or fixture command (realistic feeds and documents in a DB) so `/qa` can check data states
  without live feeds.
