---
id: T-005
title: Backend scaffold
milestone: M1
status: todo
blocked_by: [T-002, T-004]
---

## Scope
- `backend/` package via uv; FastAPI app with health endpoint
- Layer folders per T-004 (api/, services/, repos/, models/)
- ruff, pyright, pytest configured; one passing test per layer pattern
- Settings via pydantic-settings + `.env.example`
- Make/just targets or scripts: `dev`, `test`, `lint`

## Acceptance
- [ ] `test` and `lint` pass from a clean clone
- [ ] README dev instructions
