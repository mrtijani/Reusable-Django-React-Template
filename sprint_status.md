# Sprint Status

**Active sprint:** None — Phase 1 closed, Phase 2 not yet started
**Spec:** To be written

## Objective

Phase 1 delivered a walking skeleton: all seven Compose services boot healthy, and a
single health check flows end to end from the React app through the layered Django
backend to PostgreSQL, Redis, and Celery. See `sprint_history.md` for the full Phase 1
record.

## Current priority

Brainstorm and write the spec for Phase 2 — Identity and Access, then write its
implementation plan. Do not begin implementation before the spec is approved.

## Completed

None yet for Phase 2. Phase 1's completed work is recorded in `sprint_history.md`.

## Work in progress

None.

## Blockers

None.

## Acceptance conditions

Phase 1's acceptance conditions, re-verified with the stack running from a clean state
(`docker compose down -v && docker compose up -d --build`) as part of Task 16:

- [x] `cp .env.example .env && docker compose up` brings all seven services healthy —
  postgres, redis, backend, celery-worker report `healthy`; celery-beat, frontend, website
  report `running` with no restart loop (celery-beat, frontend, and website have no
  Compose healthcheck defined, by design — see `sprint_history.md`)
- [x] `GET /api/v1/health/` returns database, Redis, and Celery status as JSON —
  `{"healthy":true,"components":{"database":true,"redis":true,"celery":true}}`
- [x] The React app renders that health data via the configured API base URL —
  `http://localhost:5173/` returns 200 and the Playwright smoke test asserts the rendered
  healthy state came from the real backend
- [x] The Astro site serves a landing page — `http://localhost:4321/` returns 200
- [x] A demo Celery task runs on the worker; a scheduled task fires from beat — `echo.delay`
  returned `echo: from-acceptance`; `celery beat heartbeat` observed firing repeatedly in
  `celery-worker` logs over 60+ seconds
- [x] `scripts/test.sh` passes, including both architecture-contract tests — ends
  `All checks passed.`
- [x] `git log` shows a clean history — 32 commits, no merge conflicts or fixups needed

## Test status

`scripts/test.sh` (and `scripts/test.ps1`) pass against the seven-service stack, verified
from a clean `docker compose down -v` state as part of Phase 1 close-out (Task 16).

```bash
docker compose up -d
bash scripts/test.sh          # or: powershell -File scripts/test.ps1
```
