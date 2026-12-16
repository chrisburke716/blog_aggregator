---
id: T-016
title: "CI: fail when schema.d.ts is out of date"
milestone: M1
status: todo
blocked_by: [T-014]
---

## Goal
`frontend/src/api/schema.d.ts` is generated from the backend's OpenAPI schema (`make gen-api`) and committed.
Nothing catches a PR that changes an API schema but forgets to regenerate it: the frontend then typechecks
against stale types and CI stays green. Raised in the T-014 multi-review.

## Scope
- A CI step in `.github/workflows/check.yml` after `make check`: `make gen-api`, then
  `git diff --exit-code frontend/src/api/schema.d.ts`, failing with a hint to run `make gen-api`.
- `gen:api` builds the schema in-process from `create_app().openapi()`, so no server or network is needed.

## Acceptance
- [ ] Changing a response schema without running `make gen-api` turns the check red
- [ ] Regenerated, committed types turn it green again
