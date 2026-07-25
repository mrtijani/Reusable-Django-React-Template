# Reusable Django/React/Astro template

A private, reusable Git template for full-stack products: Django backend, React application
frontend, Astro public website, PostgreSQL, Redis, and Celery, wired together with Docker
Compose. Projects are created *from* this template and then diverge — each generated product
gets its own independent git history and does not merge continuously from here.

See `CLAUDE.md` for the architecture and delivery roadmap, and `AGENTS.md` for how work in
this repository is done (rules, commands, testing, git).

## Documentation

- [Product requirements](docs/reusable-project-template.md) — what the template is building and why.
- [Design system](docs/design-system.md) — tokens, themes, primitives, and how to rebrand.
- [Sprint status](sprint_status.md) — what is being built now.
- [Sprint history](sprint_history.md) — the record of closed sprints.
- [AGENTS.md](AGENTS.md) — how work must be done: rules, commands, testing, git.
