# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Current state

Phases 1 (Foundation) and 2 (Identity and Access) are complete. On top of the walking
skeleton, the backend has three domains — `accounts`, `organizations`, `access` — providing
cookie-based JWT authentication, organizations with database-stored per-org roles, and
backend-enforced authorization; the React app has the auth and org-management UI. See
`sprint_history.md` for the Phase 2 record.

Next: Phase 3 — Billing. Read `sprint_status.md` for the current priority and the two
planning notes carried forward from Phase 2 (generate frontend types from the OpenAPI
schema; reuse the established locking / CSRF / provider-boundary patterns).

## What is being built

A **reusable, private Git template repository** for full-stack products — not a product itself. Projects are created *from* the template and then diverge; each generated product gets its own independent git history and does **not** merge continuously from the template. Anything added here should be product-agnostic, or explicitly a placeholder a new project is expected to replace.

## Target repository structure

```text
project/
├── backend/          Django — business logic, data, auth, APIs, billing, notifications, email, Celery tasks
├── frontend/         React — authenticated product experience, dashboards, admin, user workflows
├── website/          Astro — public site: landing, pricing, docs, lead gen, registration entry points
├── docs/
├── scripts/
├── compose.yaml      Coordinates backend, frontend, website, PostgreSQL, Redis, Celery worker, Celery beat
├── .env.example
├── AGENTS.md
├── sprint_status.md
└── sprint_history.md
```

## Architectural rules

These are the constraints most likely to be violated by ordinary Django/React work, and the reason the template exists:

- **Business rules live in domain modules, never in views, API endpoints, React components, middleware, or Celery tasks.** Those layers orchestrate; they do not decide.
- **Keep presentation, application workflows, business logic, data access, external integrations, middleware, and background processing separated.** Each business domain must be independently testable.
- **Infrastructure providers sit behind boundaries.** Billing logic must not import Paystack directly — Paystack is the first provider, not the only one. Same for email: swapping providers must not touch business workflows. This is enforced: the import contract fails the build if a domain imports a vendor SDK (see `AGENTS.md`).
- **Authorization is enforced in the backend.** Frontend route protection is UX, never the security control.
- Celery failures must be recorded and observable, not silently swallowed.

## Agent workflow files

The template ships three files that coding agents are expected to read and maintain:

- `AGENTS.md` — architectural rules, required reading order, coding/testing expectations, git workflow, definition of done.
- `sprint_status.md` — active sprint: objective, planned work, current priority, WIP, completed, blockers, acceptance conditions, test status.
- `sprint_history.md` — completed sprints: scope, decisions, problems, deferred work, technical debt, lessons, recommended next steps.

**Updating the sprint documents is part of implementing a change, not a follow-up chore.** When these files exist, read `sprint_status.md` before starting work to find the current priority.

## Delivery phases

Build in this order; later phases assume the earlier ones:

1. **Foundation** — repo structure, Docker environment, Django/React/Astro apps, PostgreSQL + Redis, testing and sprint-tracking scaffolding.
2. **Identity and access** — authentication, user management, roles/permissions, protected APIs and frontend routes.
3. **Billing** — plans, subscriptions, entitlements, payment records, Paystack integration, webhook processing.
4. **Communications** — in-app notifications, email, user preferences, background delivery.
5. **Production readiness** — health checks, logging, security review, deployment docs, performance review, validation against a real sample product.

## Commands

All commands assume the stack is running (`docker compose up -d`) and are run from the
repository root.

```bash
cp .env.example .env          # first-time setup
docker compose up -d --build  # start all seven services
docker compose ps             # check service health
docker compose logs -f backend
docker compose down -v        # stop and destroy volumes

bash scripts/test.sh          # full quality gate (POSIX)
powershell -File scripts/test.ps1   # full quality gate (Windows)
```

Backend-specific, run inside the container:

```bash
docker compose exec backend pytest                                  # whole suite
docker compose exec backend pytest domains/accounts/tests/test_authentication.py -v   # one file
docker compose exec backend pytest domains/accounts/tests/test_authentication.py::test_correct_credentials_return_the_user -v  # one test
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py makemigrations
docker compose exec backend ruff check --fix .
docker compose exec backend mypy .
```

Frontend and website:

```bash
docker compose exec frontend pnpm test        # vitest
docker compose exec frontend pnpm typecheck
docker compose exec website pnpm check        # astro check
cd frontend && pnpm test:e2e                  # Playwright: health smoke + full identity flow, against the running stack
```
