# Phase 1 — Project Foundation

**Status:** Approved, ready for implementation planning
**Date:** 2026-07-22
**Source PRD:** [docs/reusable-project-template.md](../../reusable-project-template.md) §10 Phase 1

## Scope

The PRD describes five delivery phases. Each is a separate spec, plan, and implementation
cycle. This spec covers Phase 1 only.

Phase 1 delivers a **walking skeleton**: every service in the target architecture boots
through Docker Compose, a single request path runs end to end through all three
applications, and the testing and agent-workflow scaffolding is in place. No product
features.

**In scope:** repository structure, Docker environment, Django/React/Astro skeletons,
PostgreSQL, Redis, Celery worker and beat, local test harness, `AGENTS.md`,
`sprint_status.md`, `sprint_history.md`, git initialization.

**Explicitly out of scope:** authentication, users, RBAC, billing, Paystack,
notifications, email, the template initialization script, CI, production deployment
configuration. These belong to Phases 2–5.

## Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Phase 1 depth | Walking skeleton | Later phases all assume this scaffolding; nothing else can start first. |
| Backend layout | Layered domain packages | Enforces the PRD's "business rules never in views" rule structurally, not by convention. |
| Dev loop | Everything in Docker | One start command; dev matches CI and staging. Accepts slower file-watching on Windows. |
| Toolchain | Modern defaults | uv, Django 5, DRF, pytest, ruff, mypy; Vite, React, TypeScript, pnpm, Vitest, Playwright; Astro. |
| CI | Deferred | Local harness only in Phase 1; pipeline lands in Phase 5. |
| Init script | Deferred to Phase 5 | Placeholders are edited by hand for now. Writing it before all five phases are known means rewriting it four times. |

## Amendments (2026-07-22, post-approval)

Version verification against live registries surfaced three conflicts with the approved
design. All three were resolved before implementation planning:

1. **Django 5.2 LTS, not Django 6.0.** Django 6.0.7 is current but is not an LTS release;
   the next LTS (6.2) is not due until approximately April 2027. Because generated products
   do not merge from the template, each would face an individual major upgrade within
   eighteen months. Pinned to Django 5.2 LTS, supported through April 2028.
2. **Both `frontend/` and `website/` pin TypeScript 6.x.** TypeScript 7.0 is the Go-native
   compiler rewrite and does not yet expose a stable programmatic API. That breaks both
   workspaces: `astro check` cannot run under it, and `frontend/`'s `typescript-eslint`
   config does not support it either. This is documented in `AGENTS.md` and revisited once
   the ecosystem supports TypeScript 7.1.
3. **Celery is used directly, behind our own interface.** Django 6's `django.tasks`
   framework would express the provider-boundary rule well, but has no official Celery
   backend (celery/celery#10062) and would require the third-party `django-tasks-celery`
   on the critical path. It is also moot under Django 5.2. Revisit when the template
   next moves to an LTS that includes it.

## 1. Repository and service topology

```text
project/
├── backend/
│   ├── config/              settings/{base,dev,test,prod}.py, urls.py, celery.py, asgi/wsgi
│   ├── domains/             business logic — one package per domain
│   │   └── health/          the only Phase 1 domain (exemplar)
│   │       ├── services.py  pure functions; no Django request/response types
│   │       └── tests/
│   ├── api/v1/              DRF views, serializers, routers — orchestration only
│   ├── integrations/        provider adapters (empty in Phase 1; Paystack/email land here)
│   ├── tasks/               Celery tasks — thin wrappers that call domains/
│   ├── pyproject.toml       uv-managed
│   └── Dockerfile
├── frontend/                Vite + React + TS + pnpm
├── website/                 Astro + TS + pnpm
├── docs/
├── scripts/                 test.sh, test.ps1; init script deferred to Phase 5
├── compose.yaml
├── .env.example
├── AGENTS.md
├── sprint_status.md
└── sprint_history.md
```

### Compose services

Seven services:

- `postgres` — named volume for persistence, healthcheck
- `redis` — healthcheck
- `backend` — depends on postgres and redis being *healthy*; entrypoint runs `migrate` then `runserver`
- `celery-worker` — depends on backend
- `celery-beat` — depends on backend
- `frontend` — Vite dev server
- `website` — Astro dev server

All application services bind-mount source for hot reload.

### The layering rule

Import direction is one-way:

- `domains/` may **not** import from `api/`, `tasks/`, or Django's request/response layer.
- `api/` and `tasks/` both call into `domains/`.
- Business logic imports from `integrations/` interfaces, never from a vendor SDK directly.

This is the constraint that makes Phases 2–4 land as domain packages rather than fat
viewsets. It is enforced by an import-linter contract executed as a pytest test (not a CI
job, since CI is deferred).

### The `health` domain exemplar

`domains/health/services.py` exposes `check_system_health()`, returning a plain dataclass
reporting whether the database, Redis, and the Celery queue are reachable. It takes no
Django request object and returns no HTTP types.

`api/v1/` serializes that result at `GET /api/v1/health/`. The React app fetches it and
renders the result.

This single slice proves the wiring end to end and demonstrates the layering pattern in
roughly forty lines, giving `AGENTS.md` a concrete example to reference.

### Git

The directory is not yet a repository. Phase 1 begins with `git init` and an initial
commit of the PRD and `CLAUDE.md` as they currently stand.

## 2. Configuration and environment

### Settings split

`config/settings/base.py` holds shared configuration. `dev.py`, `test.py`, and `prod.py`
import from it. `DJANGO_SETTINGS_MODULE` is set per service in Compose.

Every environment-varying value is read from the environment via `django-environ`. No
value that differs between development and production is hardcoded. `prod.py` raises at
import time if a required secret is absent rather than falling back to a default — a
template that silently defaults `SECRET_KEY` ships that vulnerability into every product
built from it.

### `.env.example`

A single file at the repository root, consumed by Compose, documenting every variable with
a comment and a safe development default. The real `.env` is gitignored.

Variables required by Phase 1:

- PostgreSQL: database name, user, password, host, port
- Redis URL
- Django: secret key, debug flag, allowed hosts
- API base URLs (see below)
- Celery: broker URL, result backend URL

### Cross-service URLs

Browser-side and container-side code resolve the backend differently: the React
application running in a browser reaches Django at `localhost:8000`, while the Celery
worker reaches it at `backend:8000`. These are separate environment variables with
distinct names and documented purposes, not one variable that happens to work in one
context.

### Startup ordering

PostgreSQL and Redis declare healthchecks. The `backend` service waits on both being
healthy, not merely started, and runs `migrate` before serving. Celery worker and beat
wait on backend. This is the difference between `docker compose up` working reliably and
working most of the time.

### Windows file watching

Bind-mount file watching is the known weak point of a full-Docker loop on Windows. Vite
and Astro enable polling in their development configuration; Django's autoreloader handles
it natively. If polling overhead proves painful in practice, that is the signal to revisit
the hybrid dev mode (infrastructure in Docker, applications on the host) that was
considered and declined.

## 3. Testing and quality

Local harness only; no CI workflow in this phase.

- **Backend:** `pytest` with `pytest-django`, run inside the backend container against a
  throwaway test database. Includes the import-linter test enforcing the layering rule.
- **Frontend:** `vitest` for unit tests; one Playwright smoke test that loads the
  application and asserts the health data renders.
- **Website:** `astro check` plus a build-succeeds test.
- **Quality:** `ruff` and `mypy` on the backend; `eslint`, `prettier`, and
  `tsc --noEmit` on both JavaScript applications.
- **Entry point:** `scripts/test.sh` and `scripts/test.ps1` run the full suite in one
  command, so the definition of done in `AGENTS.md` references something executable.

## 4. Agent workflow files

### `AGENTS.md`

Written as enforceable rules, not aspirations:

- **Required reading order** — `sprint_status.md` first (to find the current priority),
  then `AGENTS.md`, then the product PRD in `docs/`.
- **The layering rule** — stated as an import direction with the specific illegal imports
  named, pointing at `domains/health/` as the worked example.
- **The provider boundary rule** — business logic imports from `integrations/` interfaces,
  never from a vendor SDK directly. Written before Paystack exists, because it is
  substantially harder to retrofit afterward.
- **Testing expectations** — every change ships tests; `scripts/test.sh` must pass.
- **Git workflow** — branch naming, commit style, no direct commits to main.
- **Definition of done** — code, passing tests, and updated sprint documents. Updating
  `sprint_status.md` is part of the change, not a follow-up chore.

### `sprint_status.md`

Ships populated with Phase 1 itself as the active sprint: objective, planned work, current
priority, work in progress, completed work, blockers, acceptance conditions, test status.
It serves as both the tracking file and a filled-in example of the format.

On Phase 1 completion it rolls into `sprint_history.md` and Phase 2 becomes the active
sprint. That roll-over demonstrates the two files working together.

### `sprint_history.md`

Ships with the section template — scope completed, decisions made, problems encountered,
deferred work, technical debt, lessons learned, recommended next steps — and a note that
entries are appended on sprint completion. No entries until Phase 1 closes.

### `CLAUDE.md`

Updated at the end of the phase: the "Current state" section no longer describes the
repository as pre-implementation, and "Planned commands" is replaced with the commands
that actually work.

## Acceptance conditions

Phase 1 is complete when, from a clean clone:

1. `cp .env.example .env && docker compose up` brings all seven services healthy with no
   manual intervention.
2. `GET /api/v1/health/` returns database, Redis, and Celery status as JSON.
3. The React application renders that health data, fetched through the configured API base
   URL.
4. The Astro site serves a landing page.
5. A demo Celery task runs on the worker and a scheduled task fires from beat, both
   observable in logs.
6. `scripts/test.sh` passes, including the import-linter test that fails if `domains/`
   imports from `api/`.
7. `git log` shows a clean initial history.
