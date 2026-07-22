# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Current state

This repository is **pre-implementation**. It contains only [docs/reusable-project-template.md](docs/reusable-project-template.md) — the PRD. There is no code, no Docker setup, no dependency manifests, and it is not yet a git repository.

Do not document build/test/lint commands here speculatively. As each stack lands, replace the relevant "Planned" section below with the commands that actually work.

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
- **Infrastructure providers sit behind boundaries.** Billing logic must not import Paystack directly — Paystack is the first provider, not the only one. Same for email: swapping providers must not touch business workflows.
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

## Planned commands

None yet. Once the Docker environment exists, the primary entry point is expected to be the root `compose.yaml`; record the actual invocations here at that point, including how to run a single backend test.
