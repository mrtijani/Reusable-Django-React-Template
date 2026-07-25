# CLAUDE.md

Strategic guidance for this repository: what it is, the architectural invariants, the
delivery roadmap, and where everything lives. For *how* to work — rules, commands, testing,
git — read `AGENTS.md`. For *what to build now*, read `sprint_status.md`.

## How this repository's guidance is layered

Three layers, highest authority first. When they conflict, the higher layer wins.

- **Strategic — this file.** The repository's purpose, the architectural invariants, the
  delivery roadmap, and the map below. Changes rarely, and is loaded into every session, so
  it stays short.
- **Tactical — `AGENTS.md`.** How work must be done: the enforced rules and their
  mechanisms, coding / testing / git expectations, commands, known exceptions, and the
  definition of done. Read it at the start of every session; it is written to be quoted in
  slices to a subagent working on a single task.
- **Operational — `sprint_status.md`, and the specs and plans under `docs/superpowers/`.**
  What to build now, and how, for the current sprint. Disposable, replaced each sprint.
  `sprint_history.md` is the record of closed sprints.

**Precedence.** An operational instruction never authorizes violating a tactical rule, and
a tactical rule never overrides a strategic invariant. If a spec or plan appears to require
breaking an architectural invariant, stop and flag it — do not follow it. This is the
guardrail that keeps a detailed plan from quietly overriding the architecture.

## What is being built

A **reusable, private Git template repository** for full-stack products — not a product itself. Projects are created *from* the template and then diverge; each generated product gets its own independent git history and does **not** merge continuously from the template. Anything added here should be product-agnostic, or explicitly a placeholder a new project is expected to replace.

## Architectural invariants

The constraints most likely to be violated by ordinary Django/React work, and the reason the
template exists. `AGENTS.md` holds the mechanisms that enforce them.

- **Business rules live in domain modules, never in views, API endpoints, React components, middleware, or Celery tasks.** Those layers orchestrate; they do not decide.
- **Keep presentation, application workflows, business logic, data access, external integrations, middleware, and background processing separated.** Each business domain must be independently testable.
- **Infrastructure providers sit behind boundaries.** Billing logic must not import Paystack directly — Paystack is the first provider, not the only one. Same for email: swapping providers must not touch business workflows. This is enforced: the import contract fails the build if a domain imports a vendor SDK (see `AGENTS.md`).
- **Authorization is enforced in the backend.** Frontend route protection is UX, never the security control.
- Celery failures must be recorded and observable, not silently swallowed.

## Delivery roadmap

Build in this order; later phases assume the earlier ones. `sprint_status.md` says which
phase is current.

1. **Foundation** — repo structure, Docker environment, Django/React/Astro apps, PostgreSQL + Redis, testing and sprint-tracking scaffolding.
2. **Identity and access** — authentication, user management, roles/permissions, protected APIs and frontend routes.
3. **Billing** — plans, subscriptions, entitlements, payment records, Paystack integration, webhook processing.
4. **Communications** — in-app notifications, email, user preferences, background delivery.
5. **Design system and UI foundation** — design tokens, light/dark themes, a primitive component library, a responsive app shell, the standard SaaS marketing site. One token file rebrands both apps.
6. **Production readiness** — health checks, logging, security review, deployment docs, performance review, validation against a real sample product.

## Where things live

```text
project/
├── backend/          Django — business logic, data, auth, APIs, billing, notifications, email, Celery tasks
├── frontend/         React — authenticated product experience, dashboards, admin, user workflows
├── website/          Astro — public site: landing, pricing, docs, lead gen, registration entry points
├── docs/             the product PRD and the specs/plans under docs/superpowers/
├── scripts/
├── compose.yaml      Coordinates backend, frontend, website, PostgreSQL, Redis, Celery worker, Celery beat
├── .env.example
├── AGENTS.md         tactical layer — how work must be done
├── sprint_status.md  operational — current priority and roadmap
└── sprint_history.md the record of closed sprints
```
