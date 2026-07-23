# AGENTS.md

Rules for coding agents working in this repository. These are requirements, not
suggestions. A change that violates them is not done, regardless of whether it works.

This is the **tactical** layer (see `CLAUDE.md`'s layering): subordinate to the
architectural invariants in `CLAUDE.md`, and governing the operational instructions in
`sprint_status.md`, specs, and plans. A plan cannot authorize breaking a rule here — if one
appears to, stop and flag it. Written to be quoted in slices: when a task needs a rule, the
relevant section travels with it.

## Required reading order

1. `sprint_status.md` — what the current priority is. Start here, every session.
2. This file — how work must be done.
3. `docs/` — the product PRD (`docs/reusable-project-template.md`) and any design specs
   under `docs/superpowers/`.

## Architecture

### The layering rule

Imports flow in one direction only:

    api/  tasks/          delivery and orchestration
       ↓
    domains/              business logic
       ↑
    integrations/         infrastructure adapters (injected in, never imported by domains)

- `domains/**` must not import `api`, `tasks`, or `integrations` (first-party layers), nor
  Django's request/delivery layer (`django.http`, `django.shortcuts`, `django.views`,
  `django.urls`, `django.template`), nor `rest_framework`, `rest_framework_simplejwt`,
  `jwt`, or `celery` (see "The provider boundary rule" below).
- `domains/**` **may** import plain `django` (e.g. `django.db` for the ORM) — this is
  deliberate, not an oversight, because Phase 2 domain models live in
  `domains/<name>/models.py`. Only the delivery-facing subpackages are off limits.
- `api/**` and `tasks/**` call into `domains/**`. Never the reverse.

This is enforced by **two** tests in `backend/tests/test_architecture.py`:

- `test_import_contracts_hold` runs the `lint-imports` console script (import-linter)
  against the contracts in `backend/pyproject.toml`'s `[tool.importlinter]` section. Those
  contracts cover only first-party top-level packages: a `forbidden` contract stops
  `domains` importing `api`, `tasks`, `integrations`, `rest_framework`,
  `rest_framework_simplejwt`, `jwt`, or `celery`, and a `layers` contract orders
  `api | tasks` above `domains`.
- `test_domains_do_not_import_delivery_or_vendor_sdks` is a separate AST-based test, because
  import-linter's `forbidden` contract type rejects subpackages of external packages
  (`django.http` is not expressible as a first-party subpackage). It walks every `.py` file
  under `backend/domains/` and fails on any `import`/`from ... import` of `django.http`,
  `django.shortcuts`, `django.views`, `django.urls`, `django.template`, `django.core.mail`,
  or `smtplib` — matching both the `import x` form and the `from parent import child` form
  (e.g. it catches `from django.core import mail`, not only `from django.core.mail import
  send_mail`).

Both tests run as part of `pytest` (see Testing below) and will fail the build.

### The user-model split: FKs vs. type annotations

Model `ForeignKey`s to the user reference `settings.AUTH_USER_MODEL`, not
`domains.accounts.models.User` — that is what keeps a tenancy or access-control app
decoupled from the concrete identity implementation, and it is enforced the normal way:
change `AUTH_USER_MODEL` and the FK still resolves.

Service-layer *type annotations*, however, import the concrete `User`. This is not an
inconsistency to be cleaned up: django-stubs resolves a `ForeignKey(settings.AUTH_USER_MODEL)`
to the concrete model at the type level regardless of the runtime setting, so a parameter
typed `AbstractBaseUser` fails mypy's `disallow_untyped_defs` checking the moment it is passed
to anything expecting the concrete type. Typing the parameter as `User` is the only annotation
that satisfies the type checker as currently configured.

What this does and does not mean: it does not mean the FK is secretly coupled to `User` —
the database constraint and Django's model resolution machinery never see the concrete class.
It does mean that swapping `AUTH_USER_MODEL` for a different model is not purely a settings
change: every service-layer signature typed `User` would need to be retyped (and would still
hit the same django-stubs resolution issue against the new concrete model). That is a known,
accepted cost of the current stubs setup, not a bug — do not "fix" it by loosening
`disallow_untyped_defs`, adding `# type: ignore`, or churning annotations back to
`AbstractBaseUser` without first resolving the stubs limitation itself.

**Business rules live in `domains/`.** Not in views, serializers, Celery tasks, React
components, or middleware. Those layers orchestrate; they do not decide. If you find
yourself writing an `if` that encodes a business decision inside a view, it belongs in a
domain service.

`backend/domains/health/` is the minimal worked example: a pure service
(`backend/domains/health/services.py`) that receives its infrastructure probes as
arguments, is unit-tested entirely with fakes, and is wired to real probes
(`backend/integrations/probes.py`) at the delivery layer in `backend/api/v1/views.py`.
The Phase 2 domains — `accounts` (identity), `organizations` (tenancy and roles), and
`access` (the permission catalogue and resolution) — are fuller examples of the same
pattern: services that take their infrastructure (an `EmailSender`, a clock) as arguments,
with delivery and cookie/JWT handling in `backend/api/v1/auth/` and `backend/api/v1/orgs/`.

### The provider boundary rule

Business logic imports provider *interfaces*, never vendor SDKs. Billing logic must not
`import paystack`. Email workflows must not import a specific email provider's client.
Concrete providers live in `backend/integrations/` behind an interface the domain defines.

Paystack is the first payment provider, not the only one. Swapping providers must not
require touching a single domain module.

**This rule is enforced, and the enforcement is itself tested.** Two mechanisms cover it,
because neither is sufficient alone:

- `backend/pyproject.toml`'s import-linter `forbidden` contract blocks top-level vendor
  packages (`rest_framework`, `rest_framework_simplejwt`, `jwt`, `celery`) and the
  first-party layers (`api`, `tasks`, `integrations`).
- `backend/tests/test_architecture.py` blocks the subpackage-level cases import-linter
  cannot express — `django.http`, `django.core.mail`, `smtplib` and the rest — by parsing
  every file under `backend/domains/` with `ast`.

Both checks have a companion test that plants a deliberate violation and asserts the check
fails, so a green suite is now evidence that something was actually checked. Adding a new
provider means adding its top-level package to the contract in the same commit.

### Authorization

Authorization is enforced in the backend. Frontend route protection is a UX affordance and
is never the security control.

**Known Phase 1 exception:** `GET /api/v1/health/` (`backend/api/v1/views.py`) uses
`permission_classes = [AllowAny]` and returns per-component status (database, Redis,
Celery) unauthenticated. This was a deliberate Phase 1 decision, not an oversight — it is
an explicit item for the Phase 5 security review. Do not "fix" it in isolation without
checking whether Phase 5 has already addressed it in `sprint_history.md`.

**Known Phase 2 exception:** registration converts every pending invitation for the
registrant's address (`backend/domains/organizations/services.py::convert_pending_invitations`,
called from `backend/api/v1/auth/registration.py`) before that address's ownership is
proven — per spec §5, invitations convert "on registration," not only via the invited
link's own accept flow. This is a deliberate Phase 2 decision, not an oversight, and it
accepts a known risk: typing an invited address into the registration form consumes that
invitation immediately, before anyone has clicked the emailed link or proven inbox
control. An attacker who knows or guesses an invited address can register with it first,
consuming the invite and attaching its membership to an account with a password the
attacker chose. What IS gated is login — the account stays inactive and cannot
authenticate until the verification email is confirmed, so there is no early *usable*
access. What is NOT gated is the invitation's consumption: if the real owner later clicks
the unsolicited verification link anyway, the account activates with the attacker's
password and the org membership already attached. This is an explicit item for the
Phase 5 security review. Do not "fix" it in isolation without checking whether Phase 5
has already addressed it in `sprint_history.md`.

### Background processing

Celery task bodies are thin wrappers that call into `domains/`. Task failures must be
recorded and observable — never swallowed.

## Coding expectations

- Follow the existing patterns in the file you are editing.
- Prefer small, focused modules. A file that has grown to do several unrelated things
  should be split as part of the work that touches it.
- No environment-varying value is hardcoded. Read it from the environment, document it in
  `.env.example`, and confirm it actually reaches the service that reads it (`docker compose
  exec -T backend printenv | grep <VAR>` after `docker compose up -d --force-recreate`) — a
  variable is not delivered just because it is documented.
- `config/settings/prod.py` fails loudly on missing secrets. Keep it that way.
- Host ports are environment-configurable, not hardcoded: `BACKEND_PORT`, `FRONTEND_PORT`,
  `WEBSITE_PORT`, `POSTGRES_PORT_HOST`, and `REDIS_PORT_HOST` in `.env` (see
  `.env.example`), all published on `127.0.0.1` only in `compose.yaml`. This matters
  because multiple projects generated from this template will otherwise collide on the
  same host ports on one machine. If you add a new published port, follow the same
  pattern: an env var with a sane default, bound to `127.0.0.1`.
- Only the `backend` service runs migrations, gated by `RUN_MIGRATIONS=true` in
  `compose.yaml` (see `backend/entrypoint.sh`). `celery-worker` and `celery-beat` build
  from the same image but do not migrate — they depend on `backend` being healthy first.
  This exists because all three racing `migrate` on first boot crashed with
  `MigrationSchemaMissing` (Django's advisory lock does not cover initial table creation).
  Do not add `RUN_MIGRATIONS: "true"` to the worker or beat environment.
- Adding a backend dependency is a two-step change, not one: (1) edit
  `backend/pyproject.toml` and run `uv lock` locally, committing the updated
  `backend/uv.lock` — the Dockerfile runs `uv sync --locked`, which fails closed on a
  lockfile that doesn't match `pyproject.toml`; and (2) recreate the container with
  `docker compose build backend && docker compose up -d backend --force-recreate -V`
  — a plain `up -d` reuses the previous container's anonymous `/app/.venv` volume,
  which shadows the freshly built image's virtualenv and leaves the new package
  missing, surfacing as a confusing `ModuleNotFoundError` instead of a build failure.
- pnpm supply-chain settings in `frontend/pnpm-workspace.yaml`
  (`minimumReleaseAgeExclude`) and `website/pnpm-workspace.yaml` (`allowBuilds: esbuild:
  true`) are deliberate, narrow exceptions with a documented reason in each file. Do not add
  entries to either file reflexively just to make an install succeed — that defeats the
  protection for every project built from this template.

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

## Testing

Every change ships tests. Business logic is tested through `domains/` with fakes, not
through the API.

Run the full gate before claiming a change is complete (stack must already be running):

```bash
docker compose up -d
bash scripts/test.sh          # or: powershell -File scripts/test.ps1
```

This runs, in order: `ruff check`, `ruff format --check`, and `mypy` against the backend;
`pytest -v` in the backend container (this includes both architecture-contract tests
above); `pnpm typecheck`, `pnpm test` (vitest), and `pnpm lint` (ESLint) in the frontend
container; `pnpm check` (astro check) and `pnpm build` in the website container; and
finally the Playwright end-to-end tests (`cd frontend && pnpm test:e2e`) — a health smoke
test and the full identity flow (register → verify → login → invite → logout against the
real stack) — run on the host against the already-running stack, not inside a container.

The Playwright step runs on the host, not in a container, so a clean machine also needs
host-side Node and pnpm, `pnpm install` run in `frontend/`, and
`pnpm exec playwright install chromium` (~130MB) done at least once beforehand — see
`CLAUDE.md`.

## Git workflow

- Branch from `main`: `feat/<short-description>`, `fix/<short-description>`.
- Conventional Commits: `feat:`, `fix:`, `test:`, `chore:`, `docs:`, `refactor:`.
- No direct commits to `main`.
- Commit frequently; each commit should leave the suite green.

## Version pins

Some pins are deliberate and must not be casually bumped:

- **Django 5.2 LTS** (`backend/pyproject.toml`: `django>=5.2,<5.3`). Not 6.x. Generated
  products do not merge from this template, so LTS is what spares each of them an
  individual major upgrade.
- **Both `frontend/` and `website/` TypeScript are pinned to `^6.0.2`** (resolving to
  6.0.3). TypeScript 7 has no stable programmatic API, which breaks both consumers:
  `astro check` cannot run under it, and `typescript-eslint` (used by `frontend/`'s ESLint
  config) does not support it either. Revisit both pins when the ecosystem supports
  TypeScript 7.1.
- **ruff is pinned exactly**: `ruff==0.15.22` in `backend/pyproject.toml`'s `dev` dependency
  group. It is pre-1.0 and lint rules shift between minor releases.

## Definition of done

A change is done when all of the following are true:

- [ ] The code works and follows the architecture rules above.
- [ ] Tests are written and `scripts/test.sh` passes in full.
- [ ] `.env.example` documents any new environment variable, and it is confirmed to actually
      reach the process that reads it — documenting it is not enough.
- [ ] `sprint_status.md` is updated to reflect the new state.

Updating `sprint_status.md` is part of implementing the change, not a follow-up chore.
