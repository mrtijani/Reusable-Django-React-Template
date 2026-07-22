# Sprint Status

**Active sprint:** Phase 1 — Project Foundation
**Started:** 2026-07-22
**Spec:** `docs/superpowers/specs/2026-07-22-phase-1-project-foundation-design.md`
**Plan:** `docs/superpowers/plans/2026-07-22-phase-1-project-foundation.md`

## Objective

Deliver a walking skeleton: all seven Compose services boot healthy, and a single health
check flows end to end from the React app through the layered Django backend to
PostgreSQL, Redis, and Celery.

## Current priority

Phase 1 implementation is complete through Task 15 (this file, `AGENTS.md`, and
`sprint_history.md`). **Task 16 — Phase 1 close-out — is the current priority and has not
run yet.** Task 16 is responsible for: re-verifying the acceptance conditions below with
the stack running, updating the root `CLAUDE.md` "Current state" section (it still
describes a pre-implementation repository), writing the Phase 1 entry in
`sprint_history.md` (which currently ships as an empty template), and handing off to
Phase 2 — Identity and Access. Do not treat Phase 1 as closed, and do not brainstorm Phase
2 work, until Task 16 has done this.

## Completed

- Repository structure, `.env.example` environment contract, `.gitattributes`
- Django skeleton with per-environment settings split; production fails fast on missing
  secrets
- `health` domain (`backend/domains/health/`) — pure, probe-injected, unit-tested with
  fakes
- Concrete database, Redis, and Celery probes in `backend/integrations/probes.py`
- `GET /api/v1/health/` returning 200 healthy / 503 degraded (intentionally unauthenticated
  in Phase 1 — see `AGENTS.md`)
- Layering rule enforced by two tests in `backend/tests/test_architecture.py`: an
  import-linter contract test (first-party layers) and an AST-based test (Django's
  request/delivery layer and `rest_framework`)
- Backend container image (uv, migrate-on-start entrypoint gated by `RUN_MIGRATIONS`)
- Celery application, demo task, scheduled heartbeat
- Seven-service Compose stack with healthchecks, dependency ordering, and
  environment-configurable host ports bound to `127.0.0.1`
- React frontend rendering live health data
- Astro public website
- Playwright smoke test covering the full chain
- `scripts/test.sh` and `scripts/test.ps1` (quality gate; currently passes)
- `AGENTS.md`, `sprint_status.md`, `sprint_history.md` (this task, Task 15)

## Work in progress

None. Task 16 (Phase 1 close-out) has not started.

## Blockers

None.

## Acceptance conditions

These are Task 16's responsibility to re-verify with the stack running before Phase 1 is
declared closed. Marked `[ ]` deliberately — Task 15 does not certify them.

- [ ] `cp .env.example .env && docker compose up` brings all seven services healthy
- [ ] `GET /api/v1/health/` returns database, Redis, and Celery status as JSON
- [ ] The React app renders that health data via the configured API base URL
- [ ] The Astro site serves a landing page
- [ ] A demo Celery task runs on the worker; a scheduled task fires from beat
- [ ] `scripts/test.sh` passes, including both architecture-contract tests
- [ ] `git log` shows a clean history

## Test status

As of the Task 15 commit, `scripts/test.sh` (and `scripts/test.ps1`) pass against the
seven-service stack. Re-run before closing Phase 1:

```bash
docker compose up -d
bash scripts/test.sh          # or: powershell -File scripts/test.ps1
```
