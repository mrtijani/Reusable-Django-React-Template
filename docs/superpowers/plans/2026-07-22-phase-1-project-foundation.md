# Phase 1 — Project Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a walking skeleton in which all seven Docker Compose services boot healthy and a single health-check request flows end to end from the React app through a layered Django backend to PostgreSQL, Redis, and Celery.

**Architecture:** A Django backend split into one-way layers — `domains/` holds pure business logic that may not import Django request types, `integrations/` holds concrete infrastructure probes and provider adapters, and `api/` plus `tasks/` orchestrate by calling into `domains/`. The single Phase 1 domain (`health`) receives its infrastructure probes by dependency injection, which makes it unit-testable with fakes and demonstrates the boundary rule that Phases 2–4 will follow. A React (Vite) app and an Astro site run as separate Compose services alongside PostgreSQL, Redis, a Celery worker, and Celery beat.

**Tech Stack:** Django 5.2 LTS, Django REST Framework, Celery, PostgreSQL 18, Redis 8, uv, pytest, ruff, mypy, import-linter, Vite, React 19, TypeScript, pnpm, Vitest, Playwright, Astro, Docker Compose.

## Global Constraints

Every task's requirements implicitly include this section.

**Pinned versions** — use these exact values; do not substitute "latest".

| Component | Pin | Notes |
|---|---|---|
| Python base image | `python:3.13-slim-trixie` | Django 5.2 supports Python 3.10–3.13. Do not use 3.14. |
| Node base image | `node:26-slim` | Current Active LTS. Do **not** use Alpine — musl breaks native builds and Playwright does not support it. |
| PostgreSQL image | `postgres:18-alpine` | |
| Redis image | `redis:8-alpine` | |
| uv (in Dockerfile) | `ghcr.io/astral-sh/uv:0.11.31` | Pin the tag; never `:latest`. |
| Django | `>=5.2,<5.3` | LTS. Not 6.x — see spec amendment 1. |
| djangorestframework | `>=3.17,<3.18` | |
| celery[redis] | `>=5.6,<5.7` | The `[redis]` extra resolves a compatible redis-py; do not pin redis-py separately. |
| psycopg[binary] | `>=3.3,<3.4` | psycopg 3. Never install `psycopg2`. |
| django-environ | `>=0.14,<0.15` | |
| pytest | `>=8.0` | |
| pytest-django | `>=4.12,<4.13` | |
| ruff | `==0.15.22` | Pre-1.0; pin exactly — lint rules shift between minors. |
| mypy | `>=2.3,<3.0` | mypy 2.x enables `--local-partial-types` and `--strict-bytes` by default. |
| import-linter | `>=2.13` | Version string is `2.13`, not `2.13.0`. |
| vite | `^8.1.5` | |
| react / react-dom | `^19.2.8` | |
| astro | `^7.1.3` | Requires Node >=22.12; our Node 26 satisfies it. |
| vitest | `^4.1.10` | |
| @playwright/test | `^1.61.1` | |
| typescript (`frontend/`) | `^6.0.2` (resolves 6.0.3) | **Must stay on 6.x** — TS 7 has no stable programmatic API, which breaks both `astro check` and `typescript-eslint`. See spec amendment 2. |
| typescript (`website/`) | `^6.0.2` (resolves 6.0.3) | **Must stay on 6.x** — TS 7 has no stable programmatic API, so `astro check` cannot run. See spec amendment 2. |

**Architectural rules** — violating any of these fails the task:

- `backend/domains/**` must not import from `backend/api/**`, `backend/tasks/**`, `backend/integrations/**`, or `django.http` / `rest_framework`. Enforced by import-linter in Task 6.
- `backend/api/**` and `backend/tasks/**` call into `backend/domains/**`, never the reverse.
- Business logic imports provider *interfaces*, never vendor SDKs directly.
- No value that differs between development and production is hardcoded. `config/settings/prod.py` raises at import time when a required secret is absent.

**Service names** (used verbatim in Compose and in cross-service URLs): `postgres`, `redis`, `backend`, `celery-worker`, `celery-beat`, `frontend`, `website`.

**Ports:** backend `8000`, frontend `5173`, website `4321`, postgres `5432`, redis `6379`.

**Commit after every task.** Use Conventional Commits (`feat:`, `test:`, `chore:`, `docs:`).

**Working directory** is the repository root unless a step says otherwise.

---

## File Structure

Files created across this plan, and what each is responsible for:

```text
.gitignore                              already exists — extended in Task 1
.env.example                            every environment variable, documented, dev-safe defaults
compose.yaml                            seven services, healthchecks, dependency ordering
AGENTS.md                               architectural rules agents must follow
sprint_status.md                        active sprint (Phase 1 itself)
sprint_history.md                       completed sprints (template only until Phase 1 closes)

scripts/test.sh                         full suite, POSIX
scripts/test.ps1                        full suite, PowerShell

backend/pyproject.toml                  deps, ruff, mypy, pytest, import-linter config
backend/Dockerfile                      uv-based image
backend/entrypoint.sh                   wait-free startup: migrate, then serve
backend/manage.py
backend/config/__init__.py              loads Celery app on Django start
backend/config/celery.py                Celery application object
backend/config/urls.py                  root URL conf
backend/config/wsgi.py
backend/config/asgi.py
backend/config/settings/base.py         shared settings, all env-driven
backend/config/settings/dev.py          local development
backend/config/settings/test.py         test runs
backend/config/settings/prod.py         production; fails fast on missing secrets
backend/domains/__init__.py
backend/domains/health/__init__.py
backend/domains/health/services.py      check_system_health() — pure, probe-injected
backend/domains/health/tests/test_services.py
backend/integrations/__init__.py
backend/integrations/probes.py          concrete database/redis/celery probes
backend/api/__init__.py
backend/api/v1/__init__.py
backend/api/v1/serializers.py           HealthReportSerializer
backend/api/v1/views.py                 health endpoint
backend/api/v1/urls.py                  /api/v1/ routes
backend/api/v1/tests/test_health_view.py
backend/tasks/__init__.py
backend/tasks/demo.py                   demo + scheduled Celery tasks
backend/tasks/tests/test_demo.py
backend/tests/test_architecture.py      runs import-linter as a test
backend/tests/test_settings.py          prod settings fail-fast behaviour

frontend/package.json
frontend/Dockerfile
frontend/vite.config.ts                 dev server + polling for Windows bind mounts
frontend/tsconfig.json
frontend/vitest.config.ts
frontend/playwright.config.ts
frontend/index.html
frontend/src/main.tsx
frontend/src/App.tsx                    renders health status
frontend/src/api/health.ts              typed fetch against VITE_API_BASE_URL
frontend/src/api/health.test.ts
frontend/src/App.test.tsx
frontend/e2e/health.spec.ts             Playwright smoke test

website/package.json
website/Dockerfile
website/astro.config.mjs                dev server + polling
website/tsconfig.json
website/src/pages/index.astro           landing page
website/src/layouts/Base.astro
```

---

### Task 1: Repository scaffolding and environment contract

**Files:**
- Modify: `.gitignore`
- Create: `.env.example`
- Create: `compose.yaml` (postgres and redis only; Task 9 adds the application services)

**Interfaces:**
- Consumes: nothing (first task).
- Produces: the canonical environment variable names every later task reads —
  `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`,
  `REDIS_URL`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`,
  `DJANGO_SETTINGS_MODULE`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`,
  `VITE_API_BASE_URL`, `INTERNAL_API_BASE_URL`, `PUBLIC_APP_URL`, `PUBLIC_SITE_URL`.

- [ ] **Step 1: Extend `.gitignore`**

Replace the entire contents of `.gitignore` with:

```gitignore
# Environment
.env
.env.local
.env.*.local

# Python
__pycache__/
*.py[cod]
*.egg-info/
.venv/
.pytest_cache/
.mypy_cache/
.ruff_cache/
htmlcov/
.coverage

# Node
node_modules/
dist/
.astro/
*.tsbuildinfo

# Celery beat runtime state (binary, rewritten on every run)
celerybeat-schedule*
celerybeat.pid

# Playwright
playwright-report/
test-results/

# Editors / OS
.vscode/
.idea/
.DS_Store
Thumbs.db
```

- [ ] **Step 2: Create `.env.example`**

Create `.env.example` with exactly this content. Every variable is documented and carries a
development-safe default.

```dotenv
# ---------------------------------------------------------------------------
# Copy to .env before running `docker compose up`. The real .env is gitignored.
# Values here are safe for local development ONLY. Never reuse them elsewhere.
# ---------------------------------------------------------------------------

# --- PostgreSQL -------------------------------------------------------------
# POSTGRES_HOST is the Compose service name; it is not reachable from the host.
POSTGRES_DB=app
POSTGRES_USER=app
POSTGRES_PASSWORD=insecure-local-password
POSTGRES_HOST=postgres
POSTGRES_PORT=5432

# --- Redis ------------------------------------------------------------------
REDIS_URL=redis://redis:6379/0

# --- Django -----------------------------------------------------------------
# DJANGO_SECRET_KEY must be replaced in every non-development environment.
# config/settings/prod.py refuses to import if it is missing or left as default.
DJANGO_SECRET_KEY=insecure-local-development-key-do-not-use-in-production
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,backend
DJANGO_SETTINGS_MODULE=config.settings.dev

# --- Celery -----------------------------------------------------------------
CELERY_BROKER_URL=redis://redis:6379/1
CELERY_RESULT_BACKEND=redis://redis:6379/2

# --- Host port bindings -----------------------------------------------------
# All services publish on 127.0.0.1 only. Change these when running several
# projects generated from this template on one machine — otherwise every
# generated project collides with every other one on the same host ports.
# BACKEND_PORT must stay in sync with the port in VITE_API_BASE_URL below.
BACKEND_PORT=8000
FRONTEND_PORT=5173
WEBSITE_PORT=4321
POSTGRES_PORT_HOST=5432
REDIS_PORT_HOST=6379

# --- Cross-service URLs -----------------------------------------------------
# These two are NOT interchangeable and this is the most common source of
# confusion in a containerised stack:
#
#   VITE_API_BASE_URL    resolved by the BROWSER, which is outside Docker's
#                        network and must use a published host port.
#   INTERNAL_API_BASE_URL resolved by OTHER CONTAINERS, which use Compose
#                        service names on the internal network.
VITE_API_BASE_URL=http://localhost:8000
INTERNAL_API_BASE_URL=http://backend:8000

# Public URLs of the two front-end surfaces, used for links between them.
PUBLIC_APP_URL=http://localhost:5173
PUBLIC_SITE_URL=http://localhost:4321
```

- [ ] **Step 3: Verify the file is ignored correctly**

Run:

```bash
cp .env.example .env && git status --short
```

Expected: `.env.example` and `.gitignore` appear as changes; `.env` does **not** appear.
If `.env` appears, `.gitignore` is wrong — fix before continuing.

- [ ] **Step 4: Create `compose.yaml` with the infrastructure services**

Only `postgres` and `redis` for now. Task 9 replaces this file with the full version once
the backend image exists. They land here because Task 4's database probe test needs a live
PostgreSQL, five tasks before the application services are containerised.

```yaml
name: project-template

services:
  postgres:
    image: postgres:18-alpine
    environment:
      POSTGRES_DB: ${POSTGRES_DB}
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - postgres-data:/var/lib/postgresql
    ports:
      # Bound to loopback: the dev credentials are weak by design, so the
      # database must not be reachable from the local network.
      - "127.0.0.1:${POSTGRES_PORT_HOST:-5432}:5432"
    healthcheck:
      # -d and -U make this fail correctly when the role or database is wrong,
      # rather than reporting healthy against the default postgres database.
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 5s
      timeout: 5s
      retries: 10
      start_period: 10s

  redis:
    image: redis:8-alpine
    ports:
      # Redis has no authentication configured; loopback only.
      - "127.0.0.1:${REDIS_PORT_HOST:-6379}:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

volumes:
  postgres-data:
```

- [ ] **Step 5: Verify both services start healthy**

```bash
docker compose config --quiet
docker compose up -d
docker compose ps
```

Expected: `postgres` and `redis` both report `healthy`.

**Important for later tasks:** `POSTGRES_HOST=postgres` in `.env` resolves only inside the
Docker network. When running `pytest` on the host (Tasks 2–8), override it — and use the
literal IPv4 address, not `localhost`:

```bash
POSTGRES_HOST=127.0.0.1 uv run pytest
```

Use `127.0.0.1`, never `localhost`. On Windows `localhost` resolves IPv6-first to `::1`,
Docker publishes the port on IPv4 only, and Django's connection has no timeout — so the
test suite hangs indefinitely rather than failing.

Note also that nothing auto-loads the root `.env` for host-run pytest: `django-environ`
reads the process environment, and Compose is what injects it for containers. When running
pytest on the host you must export the variables yourself, e.g.

```bash
POSTGRES_HOST=127.0.0.1 POSTGRES_DB=app POSTGRES_USER=app   POSTGRES_PASSWORD=insecure-local-password   DJANGO_SECRET_KEY=dev REDIS_URL=redis://127.0.0.1:6379/0   uv run pytest
```

From Task 14 onward the suite runs inside the containers via `docker compose exec`, where
Compose supplies all of this and the problem disappears.

- [ ] **Step 6: Commit**

```bash
git add .gitignore .env.example compose.yaml
git commit -m "chore: add environment contract, gitignore, and infrastructure services"
```

---

### Task 2: Django project skeleton and settings split

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/manage.py`
- Create: `backend/config/__init__.py`
- Create: `backend/config/urls.py`
- Create: `backend/config/wsgi.py`
- Create: `backend/config/asgi.py`
- Create: `backend/config/settings/__init__.py`
- Create: `backend/config/settings/base.py`
- Create: `backend/config/settings/dev.py`
- Create: `backend/config/settings/test.py`
- Create: `backend/config/settings/prod.py`
- Test: `backend/tests/__init__.py`, `backend/tests/test_settings.py`

**Interfaces:**
- Consumes: environment variable names from Task 1.
- Produces: `config.settings.{base,dev,test,prod}` modules; `DATABASES`, `REST_FRAMEWORK`,
  and `env` (a `django_environ.Env` instance) available from `config.settings.base`.
  `MissingSecretError` exception class in `config.settings.prod`.

- [ ] **Step 1: Create `backend/pyproject.toml`**

```toml
[project]
name = "backend"
version = "0.1.0"
description = "Django backend for the project template"
requires-python = ">=3.13,<3.14"
dependencies = [
    "django>=5.2,<5.3",
    "djangorestframework>=3.17,<3.18",
    "celery[redis]>=5.6,<5.7",
    "psycopg[binary]>=3.3,<3.4",
    "django-environ>=0.14,<0.15",
    "django-cors-headers>=4.6,<5.0",
]

[dependency-groups]
dev = [
    "pytest>=8.0",
    "pytest-django>=4.12,<4.13",
    "ruff==0.15.22",
    "mypy>=2.3,<3.0",
    "django-stubs>=5.1",
    "djangorestframework-stubs>=3.15",
    "import-linter>=2.13",
]

[tool.pytest.ini_options]
DJANGO_SETTINGS_MODULE = "config.settings.test"
python_files = ["test_*.py"]
testpaths = ["domains", "api", "tasks", "tests"]

[tool.ruff]
line-length = 100
target-version = "py313"

[tool.ruff.lint]
select = ["E", "F", "I", "UP", "B", "DJ"]

[tool.mypy]
python_version = "3.13"
plugins = ["mypy_django_plugin.main"]
warn_unused_ignores = true
disallow_untyped_defs = true
exclude = ["migrations/"]

[tool.django-stubs]
django_settings_module = "config.settings.test"

# --- Architectural boundaries. Enforced as a test in Task 6. ---------------
[tool.importlinter]
root_package = "."
include_external_packages = true

[[tool.importlinter.contracts]]
name = "Domains must not depend on delivery, infrastructure, or HTTP layers"
type = "forbidden"
source_modules = ["domains"]
forbidden_modules = [
    "api",
    "tasks",
    "integrations",
    "django.http",
    "rest_framework",
]

[[tool.importlinter.contracts]]
name = "Layers are ordered: delivery above domains"
type = "layers"
layers = ["api | tasks", "domains"]
```

- [ ] **Step 2: Create `backend/manage.py`**

```python
#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""

import os
import sys


def main() -> None:
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")
    from django.core.management import execute_from_command_line

    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
```

- [ ] **Step 3: Create the settings package**

`backend/config/settings/__init__.py` — empty file.

`backend/config/settings/base.py`:

```python
"""Settings shared by every environment.

No value that varies between environments may be hardcoded here. Read it from
the environment instead, and document it in the repository-root .env.example.
"""

from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent.parent

env = environ.Env()

SECRET_KEY = env("DJANGO_SECRET_KEY", default="unsafe-default-overridden-per-environment")
DEBUG = env.bool("DJANGO_DEBUG", default=False)
ALLOWED_HOSTS = env.list("DJANGO_ALLOWED_HOSTS", default=["localhost", "127.0.0.1"])

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", default="app"),
        "USER": env("POSTGRES_USER", default="app"),
        "PASSWORD": env("POSTGRES_PASSWORD", default=""),
        "HOST": env("POSTGRES_HOST", default="postgres"),
        "PORT": env.int("POSTGRES_PORT", default=5432),
    }
}

REDIS_URL = env("REDIS_URL", default="redis://redis:6379/0")

CELERY_BROKER_URL = env("CELERY_BROKER_URL", default="redis://redis:6379/1")
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", default="redis://redis:6379/2")
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300

REST_FRAMEWORK = {
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
}

CORS_ALLOWED_ORIGINS = env.list(
    "CORS_ALLOWED_ORIGINS",
    default=["http://localhost:5173", "http://localhost:4321"],
)

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {"format": "{levelname} {asctime} {name} {message}", "style": "{"},
    },
    "handlers": {
        "console": {"class": "logging.StreamHandler", "formatter": "verbose"},
    },
    "root": {"handlers": ["console"], "level": env("DJANGO_LOG_LEVEL", default="INFO")},
}
```

`backend/config/settings/dev.py`:

```python
"""Local development settings."""

from .base import *  # noqa: F403
from .base import env

DEBUG = env.bool("DJANGO_DEBUG", default=True)

# Django's autoreloader handles bind-mounted source changes natively.
INSTALLED_APPS += []  # noqa: F405
```

`backend/config/settings/test.py`:

```python
"""Settings for automated test runs.

Uses a throwaway database and an in-memory Celery broker so tests never touch
real infrastructure.
"""

from .base import *  # noqa: F403

DEBUG = False

CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
```

`backend/config/settings/prod.py`:

```python
"""Production settings.

Fails at import time when a required secret is absent. A template that silently
falls back to an insecure default ships that vulnerability into every product
built from it, so the failure is deliberate and loud.
"""

import os

from .base import *  # noqa: F403

DEBUG = False

_INSECURE_DEFAULTS = frozenset(
    {
        "",
        "unsafe-default-overridden-per-environment",
        "insecure-local-development-key-do-not-use-in-production",
    }
)

REQUIRED_SECRETS = ("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD")


class MissingSecretError(RuntimeError):
    """Raised when production configuration is incomplete."""


def _require_secrets() -> None:
    missing = [
        name
        for name in REQUIRED_SECRETS
        if os.environ.get(name, "").strip() in _INSECURE_DEFAULTS
    ]
    if missing:
        raise MissingSecretError(
            "Refusing to start: these environment variables are missing or still set to "
            f"an insecure development default: {', '.join(sorted(missing))}"
        )


_require_secrets()

SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]

SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
```

- [ ] **Step 4: Create the remaining config modules**

`backend/config/__init__.py` — leave empty for now; Task 8 adds the Celery import.

`backend/config/urls.py`:

```python
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/v1/", include("api.v1.urls")),
]
```

`backend/config/wsgi.py`:

```python
import os

from django.core.wsgi import get_wsgi_application

# Fail safe, not open: wsgi.py is the PRODUCTION entry point (gunicorn/uvicorn).
# Defaulting to dev here means a misconfigured deployment silently serves with
# DEBUG=True. Defaulting to prod means it refuses to start without real secrets.
# Local development goes through manage.py, which defaults to dev.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_wsgi_application()
```

`backend/config/asgi.py`:

```python
import os

from django.core.asgi import get_asgi_application

# Fail safe, not open: asgi.py is the PRODUCTION entry point. Defaulting to dev
# means a misconfigured deployment silently serves with DEBUG=True. Defaulting
# to prod means it refuses to start without real secrets. Local development
# goes through manage.py, which defaults to dev.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.prod")

application = get_asgi_application()
```

> `config/urls.py` references `api.v1.urls`, which Task 5 creates. The backend will not
> start until then. That is expected; Task 2 is verified by the settings test below, which
> does not load the URL conf.

- [ ] **Step 5: Write the failing test for production fail-fast behaviour**

Create `backend/tests/__init__.py` (empty) and `backend/tests/test_settings.py`:

```python
"""The production settings module must refuse to import without real secrets."""

import importlib
import os
from unittest import mock

import pytest


def _reimport_prod():
    import config.settings.prod as prod_module

    return importlib.reload(prod_module)


def test_prod_settings_raise_when_secret_key_missing() -> None:
    env = {k: v for k, v in os.environ.items() if k != "DJANGO_SECRET_KEY"}
    env["POSTGRES_PASSWORD"] = "a-real-password"
    with mock.patch.dict(os.environ, env, clear=True):
        with pytest.raises(Exception) as excinfo:
            _reimport_prod()
        assert "DJANGO_SECRET_KEY" in str(excinfo.value)


def test_prod_settings_raise_when_secret_key_is_the_development_default() -> None:
    env = {
        "DJANGO_SECRET_KEY": "insecure-local-development-key-do-not-use-in-production",
        "POSTGRES_PASSWORD": "a-real-password",
    }
    with mock.patch.dict(os.environ, env, clear=True):
        with pytest.raises(Exception) as excinfo:
            _reimport_prod()
        assert "DJANGO_SECRET_KEY" in str(excinfo.value)


def test_prod_settings_import_cleanly_with_real_secrets() -> None:
    env = {
        "DJANGO_SECRET_KEY": "a-genuinely-random-production-value",
        "POSTGRES_PASSWORD": "a-real-password",
    }
    with mock.patch.dict(os.environ, env, clear=True):
        prod = _reimport_prod()
        assert prod.DEBUG is False
        assert prod.SESSION_COOKIE_SECURE is True
```

- [ ] **Step 6: Install dependencies and run the test to verify it passes**

Run from `backend/`:

```bash
uv sync
uv run pytest tests/test_settings.py -v
```

Expected: 3 passed. If `test_prod_settings_import_cleanly_with_real_secrets` fails on a
missing database connection, the import is doing too much — settings modules must not
connect to anything at import time.

- [ ] **Step 7: Commit**

```bash
git add backend/
git commit -m "feat: add Django project skeleton with environment-driven settings split"
```

---

### Task 3: The `health` domain (pure business logic)

**Files:**
- Create: `backend/domains/__init__.py`
- Create: `backend/domains/health/__init__.py`
- Create: `backend/domains/health/services.py`
- Test: `backend/domains/health/tests/__init__.py`, `backend/domains/health/tests/test_services.py`

**Interfaces:**
- Consumes: nothing from earlier tasks — this module imports no project code by design.
- Produces:
  - `HealthReport` — frozen dataclass with `database: bool`, `redis: bool`, `celery: bool`,
    and a `healthy: bool` property.
  - `Probe` — type alias `Callable[[], bool]`.
  - `check_system_health(*, probe_database: Probe, probe_redis: Probe, probe_celery: Probe) -> HealthReport`

- [ ] **Step 1: Write the failing test**

Create `backend/domains/health/tests/__init__.py` (empty) and
`backend/domains/health/tests/test_services.py`:

```python
"""The health domain is pure: it receives probes and reports on them.

These tests use fakes and touch no infrastructure, which is the point of the
dependency-injection design.
"""

from domains.health.services import HealthReport, check_system_health


def _always(value: bool):
    return lambda: value


def _raises():
    def probe() -> bool:
        raise ConnectionError("unreachable")

    return probe


def test_reports_all_healthy_when_every_probe_succeeds() -> None:
    report = check_system_health(
        probe_database=_always(True),
        probe_redis=_always(True),
        probe_celery=_always(True),
    )
    assert report == HealthReport(database=True, redis=True, celery=True)
    assert report.healthy is True


def test_reports_unhealthy_component_when_a_probe_returns_false() -> None:
    report = check_system_health(
        probe_database=_always(True),
        probe_redis=_always(False),
        probe_celery=_always(True),
    )
    assert report.redis is False
    assert report.healthy is False


def test_a_raising_probe_is_reported_as_unhealthy_not_propagated() -> None:
    report = check_system_health(
        probe_database=_raises(),
        probe_redis=_always(True),
        probe_celery=_always(True),
    )
    assert report.database is False
    assert report.healthy is False


def test_report_is_immutable() -> None:
    import dataclasses

    import pytest

    report = check_system_health(
        probe_database=_always(True),
        probe_redis=_always(True),
        probe_celery=_always(True),
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        report.database = False  # type: ignore[misc]
```

- [ ] **Step 2: Run the test to verify it fails**

Run from `backend/`:

```bash
uv run pytest domains/health/tests/test_services.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'domains.health.services'`.

- [ ] **Step 3: Write the minimal implementation**

Create `backend/domains/__init__.py` and `backend/domains/health/__init__.py` (both empty).

`backend/domains/health/services.py`:

```python
"""System health as a business concern.

This module imports nothing from api/, tasks/, integrations/, or Django. It
receives probes as arguments, which is what keeps it testable with fakes and
independent of how the infrastructure is actually reached. Concrete probes live
in integrations/probes.py and are wired together at the delivery layer.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable

Probe = Callable[[], bool]


@dataclasses.dataclass(frozen=True)
class HealthReport:
    """The reachability of each infrastructure dependency."""

    database: bool
    redis: bool
    celery: bool

    @property
    def healthy(self) -> bool:
        return self.database and self.redis and self.celery


def _run(probe: Probe) -> bool:
    """Run a probe, treating any failure as unhealthy rather than an error.

    A health endpoint that raises when a dependency is down is useless — the
    caller needs the report, not the exception.
    """
    try:
        return bool(probe())
    except Exception:
        return False


def check_system_health(
    *,
    probe_database: Probe,
    probe_redis: Probe,
    probe_celery: Probe,
) -> HealthReport:
    """Report on each infrastructure dependency without raising."""
    return HealthReport(
        database=_run(probe_database),
        redis=_run(probe_redis),
        celery=_run(probe_celery),
    )
```

- [ ] **Step 4: Run the test to verify it passes**

```bash
uv run pytest domains/health/tests/test_services.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Commit**

```bash
git add backend/domains/
git commit -m "feat: add health domain with probe-injected system health check"
```

---

### Task 4: Concrete infrastructure probes

**Files:**
- Create: `backend/integrations/__init__.py`
- Create: `backend/integrations/probes.py`
- Test: `backend/integrations/tests/__init__.py`, `backend/integrations/tests/test_probes.py`

**Interfaces:**
- Consumes: `Probe` type from `domains.health.services` (type-only import; permitted because
  `integrations` sits below the delivery layer and above nothing).
- Produces:
  - `probe_database() -> bool` — executes `SELECT 1`.
  - `probe_redis() -> bool` — pings Redis at `settings.REDIS_URL`.
  - `probe_celery() -> bool` — returns `True` when at least one worker replies to a ping.

- [ ] **Step 1: Write the failing test**

Create `backend/integrations/tests/__init__.py` (empty) and
`backend/integrations/tests/test_probes.py`:

```python
"""Probes are thin adapters. We test that they report correctly, using the real
database (pytest-django provides it) and fakes for the network services."""

from unittest import mock

import pytest

from integrations import probes


@pytest.mark.django_db
def test_probe_database_returns_true_against_a_live_database() -> None:
    assert probes.probe_database() is True


def test_probe_redis_returns_true_when_ping_succeeds() -> None:
    fake_client = mock.Mock()
    fake_client.ping.return_value = True
    with mock.patch.object(probes, "_redis_client", return_value=fake_client):
        assert probes.probe_redis() is True


def test_probe_redis_returns_false_when_ping_fails() -> None:
    fake_client = mock.Mock()
    fake_client.ping.side_effect = ConnectionError("down")
    with mock.patch.object(probes, "_redis_client", return_value=fake_client):
        assert probes.probe_redis() is False


def test_probe_celery_returns_true_when_a_worker_replies() -> None:
    fake_control = mock.Mock()
    fake_control.ping.return_value = [{"celery@worker": {"ok": "pong"}}]
    with mock.patch.object(probes, "_celery_control", return_value=fake_control):
        assert probes.probe_celery() is True


def test_probe_celery_returns_false_when_no_worker_replies() -> None:
    fake_control = mock.Mock()
    fake_control.ping.return_value = []
    with mock.patch.object(probes, "_celery_control", return_value=fake_control):
        assert probes.probe_celery() is False
```

- [ ] **Step 2: Run the test to verify it fails**

```bash
uv run pytest integrations/tests/test_probes.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'integrations.probes'`.

- [ ] **Step 3: Write the implementation**

Create `backend/integrations/__init__.py` (empty) and `backend/integrations/probes.py`:

```python
"""Concrete reachability probes for infrastructure dependencies.

Each probe returns a plain bool and swallows nothing — the domain layer decides
how to treat failures. The indirection through _redis_client and _celery_control
exists so tests can substitute fakes without patching third-party internals.
"""

from __future__ import annotations

import redis
from django.conf import settings
from django.db import connection


def _redis_client() -> redis.Redis:
    return redis.Redis.from_url(settings.REDIS_URL)


def _celery_control():
    from config.celery import app

    return app.control


def probe_database() -> bool:
    """True when a trivial query round-trips."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
        return cursor.fetchone() == (1,)


def probe_redis() -> bool:
    """True when Redis answers PING."""
    try:
        return bool(_redis_client().ping())
    except Exception:
        return False


def probe_celery() -> bool:
    """True when at least one Celery worker answers a ping within the timeout."""
    try:
        replies = _celery_control().ping(timeout=1.0)
    except Exception:
        return False
    return bool(replies)
```

> `probe_celery` imports `config.celery` lazily inside the function. Task 8 creates that
> module; importing it at module scope here would make `integrations` unimportable until
> then, and would couple import order to Celery startup.

- [ ] **Step 4: Run the test to verify it passes**

```bash
uv run pytest integrations/tests/test_probes.py -v
```

Expected: 5 passed. The `probe_database` test requires a running PostgreSQL. If it errors
with a connection refusal, start it first: `docker compose up -d postgres` (the service
lands in Task 7; before then, run any local PostgreSQL matching `.env`).

- [ ] **Step 5: Commit**

```bash
git add backend/integrations/
git commit -m "feat: add concrete database, redis, and celery probes"
```

---

### Task 5: The health API endpoint

**Files:**
- Create: `backend/api/__init__.py`
- Create: `backend/api/v1/__init__.py`
- Create: `backend/api/v1/serializers.py`
- Create: `backend/api/v1/views.py`
- Create: `backend/api/v1/urls.py`
- Test: `backend/api/v1/tests/__init__.py`, `backend/api/v1/tests/test_health_view.py`

**Interfaces:**
- Consumes: `check_system_health`, `HealthReport` from `domains.health.services`;
  `probe_database`, `probe_redis`, `probe_celery` from `integrations.probes`.
- Produces: `GET /api/v1/health/` returning
  `{"healthy": bool, "components": {"database": bool, "redis": bool, "celery": bool}}`
  with HTTP 200 when healthy and HTTP 503 when not.

- [ ] **Step 1: Write the failing test**

Create `backend/api/v1/tests/__init__.py` (empty) and
`backend/api/v1/tests/test_health_view.py`:

```python
"""The view orchestrates: it wires probes to the domain and serialises the result.
It must contain no health logic of its own."""

from unittest import mock

import pytest
from rest_framework.test import APIClient

from domains.health.services import HealthReport


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def test_returns_200_and_full_report_when_everything_is_healthy(client: APIClient) -> None:
    healthy = HealthReport(database=True, redis=True, celery=True)
    with mock.patch("api.v1.views.check_system_health", return_value=healthy):
        response = client.get("/api/v1/health/")

    assert response.status_code == 200
    assert response.json() == {
        "healthy": True,
        "components": {"database": True, "redis": True, "celery": True},
    }


def test_returns_503_when_any_component_is_unhealthy(client: APIClient) -> None:
    degraded = HealthReport(database=True, redis=False, celery=True)
    with mock.patch("api.v1.views.check_system_health", return_value=degraded):
        response = client.get("/api/v1/health/")

    assert response.status_code == 503
    assert response.json()["healthy"] is False
    assert response.json()["components"]["redis"] is False


def test_view_passes_the_concrete_probes_to_the_domain(client: APIClient) -> None:
    """Guards the wiring: the view must inject integrations' probes, not its own."""
    from integrations import probes

    healthy = HealthReport(database=True, redis=True, celery=True)
    with mock.patch("api.v1.views.check_system_health", return_value=healthy) as spy:
        client.get("/api/v1/health/")

    spy.assert_called_once_with(
        probe_database=probes.probe_database,
        probe_redis=probes.probe_redis,
        probe_celery=probes.probe_celery,
    )
```

- [ ] **Step 2: Run the test to verify it fails**

```bash
uv run pytest api/v1/tests/test_health_view.py -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'api.v1.views'`.

- [ ] **Step 3: Write the implementation**

Create `backend/api/__init__.py` and `backend/api/v1/__init__.py` (both empty).

`backend/api/v1/serializers.py`:

```python
"""Serialisation for the v1 API. Shapes domain objects into wire format; it
makes no decisions."""

from rest_framework import serializers


class HealthComponentsSerializer(serializers.Serializer):
    database = serializers.BooleanField()
    redis = serializers.BooleanField()
    celery = serializers.BooleanField()


class HealthReportSerializer(serializers.Serializer):
    healthy = serializers.BooleanField()
    components = HealthComponentsSerializer()
```

`backend/api/v1/views.py`:

```python
"""Delivery layer for v1.

Views orchestrate: they gather dependencies, call into domains/, and serialise
the result. Any `if` statement expressing a business rule belongs in domains/,
not here.
"""

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from domains.health.services import check_system_health
from integrations import probes

from .serializers import HealthReportSerializer


class HealthView(APIView):
    """Report reachability of the system's infrastructure dependencies."""

    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        report = check_system_health(
            probe_database=probes.probe_database,
            probe_redis=probes.probe_redis,
            probe_celery=probes.probe_celery,
        )
        payload = HealthReportSerializer(
            {
                "healthy": report.healthy,
                "components": {
                    "database": report.database,
                    "redis": report.redis,
                    "celery": report.celery,
                },
            }
        ).data
        http_status = (
            status.HTTP_200_OK if report.healthy else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        return Response(payload, status=http_status)
```

`backend/api/v1/urls.py`:

```python
from django.urls import path

from .views import HealthView

app_name = "v1"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
]
```

- [ ] **Step 4: Run the test to verify it passes**

```bash
uv run pytest api/ -v
```

Expected: 3 passed.

- [ ] **Step 5: Run the whole backend suite**

```bash
uv run pytest -v
```

Expected: all tests pass (settings, domain, probes, view).

- [ ] **Step 6: Commit**

```bash
git add backend/api/
git commit -m "feat: add v1 health endpoint wiring probes to the health domain"
```

---

### Task 6: Enforce the layering rule as a test

**Files:**
- Create: `backend/tests/test_architecture.py`

**Interfaces:**
- Consumes: the `[tool.importlinter]` contracts defined in `backend/pyproject.toml` (Task 2).
- Produces: a test that fails whenever the layering rule is violated.

- [ ] **Step 1: Write the test**

Create `backend/tests/test_architecture.py`:

```python
"""The layering rule is executable, not advisory.

domains/ holds business logic and must stay ignorant of how it is delivered or
what infrastructure backs it. This test is what stops that rule from eroding one
convenient import at a time.
"""

import subprocess
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parent.parent


def test_import_contracts_hold() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "importlinter.cli", "lint"],
        cwd=BACKEND_ROOT,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, (
        "Architectural import contracts are broken.\n\n"
        f"{result.stdout}\n{result.stderr}"
    )
```

- [ ] **Step 2: Run it to verify the contracts currently hold**

```bash
uv run pytest tests/test_architecture.py -v
```

Expected: PASS.

- [ ] **Step 3: Verify the test actually catches a violation**

A contract test that cannot fail is worthless. Temporarily add this line to the top of
`backend/domains/health/services.py`:

```python
from rest_framework.response import Response  # TEMPORARY — must be removed
```

Run:

```bash
uv run pytest tests/test_architecture.py -v
```

Expected: **FAIL**, with output naming the forbidden `domains -> rest_framework` import.
If it passes, the import-linter configuration is not being picked up — check that
`root_package` and the `source_modules` paths in `pyproject.toml` match the real package
names before continuing.

- [ ] **Step 4: Remove the temporary violation and re-run**

Delete the `from rest_framework.response import Response` line, then:

```bash
uv run pytest tests/test_architecture.py -v
```

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add backend/tests/test_architecture.py
git commit -m "test: enforce domain layering rule with import-linter contract test"
```

---

### Task 7: Backend container image

**Files:**
- Create: `backend/Dockerfile`
- Create: `backend/entrypoint.sh`
- Create: `backend/.dockerignore`

**Interfaces:**
- Consumes: `backend/pyproject.toml` and `backend/uv.lock` (generated by `uv sync` in Task 2).
- Produces: an image whose default command runs migrations then serves on `0.0.0.0:8000`.

- [ ] **Step 1: Create `backend/.dockerignore`**

```dockerignore
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
.ruff_cache/
.git/

# Never bake secrets into the image. COPY . /app would otherwise pick these up.
# .env.example is at the repo root, not here, so nothing needs re-including.
.env
.env.*
```

- [ ] **Step 2: Create `backend/Dockerfile`**

```dockerfile
# syntax=docker/dockerfile:1
FROM python:3.13-slim-trixie

# Pin uv by tag; never use :latest in a template others will inherit.
COPY --from=ghcr.io/astral-sh/uv:0.11.31 /uv /uvx /bin/

# UV_LINK_MODE=copy is required when using cache mounts.
ENV UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Install dependencies in their own layer so application edits do not
# invalidate the dependency cache.
RUN --mount=type=cache,target=/root/.cache/uv \
    --mount=type=bind,source=uv.lock,target=uv.lock \
    --mount=type=bind,source=pyproject.toml,target=pyproject.toml \
    uv sync --locked --no-install-project

COPY . /app

RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked

RUN chmod +x /app/entrypoint.sh

EXPOSE 8000

ENTRYPOINT ["/app/entrypoint.sh"]
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
```

- [ ] **Step 3: Create `backend/entrypoint.sh`**

```bash
#!/usr/bin/env bash
# Applies migrations before handing off to the container command.
#
# Compose already guarantees PostgreSQL is *healthy* before this runs, so there
# is deliberately no wait-for-it loop here — if the database is unreachable at
# this point that is a real failure and should surface loudly, not be retried
# into a timeout.
set -euo pipefail

# Only ONE service may migrate. The worker and beat are built from this same
# image and start alongside the backend; when all three ran migrate together,
# first boot raced on creating django_migrations itself and beat died with
# MigrationSchemaMissing. Django's advisory lock does not cover that initial
# table creation. The backend sets RUN_MIGRATIONS=true; worker and beat wait
# for the backend to be healthy, so migrations are already applied when they
# start.
if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
    echo "==> Applying database migrations"
    python manage.py migrate --noinput
else
    echo "==> Skipping migrations (RUN_MIGRATIONS is not 'true')"
fi

echo "==> Starting: $*"
exec "$@"
```

> **Line endings matter.** This file must use LF, not CRLF, or the container will fail with
> `exec format error`. Add `*.sh text eol=lf` to a root `.gitattributes` file:
>
> ```gitattributes
> * text=auto
> *.sh text eol=lf
> ```

- [ ] **Step 4: Create the `.gitattributes` file described above**

Create `.gitattributes` at the repository root:

```gitattributes
* text=auto
*.sh text eol=lf
```

- [ ] **Step 5: Build the image to verify it succeeds**

```bash
docker build -t template-backend ./backend
```

Expected: build completes. If `uv sync --locked` fails with a stale-lockfile error, run
`uv lock` in `backend/` and rebuild.

- [ ] **Step 6: Commit**

```bash
git add backend/Dockerfile backend/entrypoint.sh backend/.dockerignore .gitattributes backend/uv.lock
git commit -m "feat: containerise the backend with uv and migrate-on-start entrypoint"
```

---

### Task 8: Celery application and demo tasks

**Files:**
- Create: `backend/config/celery.py`
- Modify: `backend/config/__init__.py`
- Create: `backend/tasks/__init__.py`
- Create: `backend/tasks/demo.py`
- Test: `backend/tasks/tests/__init__.py`, `backend/tasks/tests/test_demo.py`

**Interfaces:**
- Consumes: `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND` from `config.settings.base`.
- Produces:
  - `config.celery.app` — the Celery application object, imported by `integrations.probes`.
  - `tasks.demo.echo(message: str) -> str` — on-demand demo task.
  - `tasks.demo.heartbeat() -> str` — scheduled task, fires every 60 seconds via beat.

- [ ] **Step 1: Write the failing test**

Create `backend/tasks/tests/__init__.py` (empty) and `backend/tasks/tests/test_demo.py`:

```python
"""Tasks are thin. These tests confirm they are registered and return correctly;
they deliberately do not test business logic, because tasks must not contain any."""

from config.celery import app
from tasks.demo import echo, heartbeat


def test_celery_app_is_configured_with_the_project_broker() -> None:
    from django.conf import settings

    assert app.conf.broker_url == settings.CELERY_BROKER_URL


def test_echo_task_is_registered() -> None:
    assert "tasks.demo.echo" in app.tasks


def test_heartbeat_task_is_registered() -> None:
    assert "tasks.demo.heartbeat" in app.tasks


def test_echo_returns_its_message() -> None:
    # CELERY_TASK_ALWAYS_EAGER is set in config/settings/test.py, so this runs inline.
    result = echo.delay("hello")
    assert result.get(timeout=5) == "echo: hello"


def test_heartbeat_returns_an_ok_marker() -> None:
    result = heartbeat.delay()
    assert result.get(timeout=5) == "heartbeat ok"


def test_beat_schedule_contains_the_heartbeat() -> None:
    assert "heartbeat-every-minute" in app.conf.beat_schedule
    entry = app.conf.beat_schedule["heartbeat-every-minute"]
    assert entry["task"] == "tasks.demo.heartbeat"
    assert entry["schedule"] == 60.0
```

- [ ] **Step 2: Run the test to verify it fails**

```bash
uv run pytest tasks/ -v
```

Expected: FAIL — `ModuleNotFoundError: No module named 'config.celery'`.

- [ ] **Step 3: Write the implementation**

`backend/config/celery.py`:

```python
"""Celery application.

Task modules live in tasks/ and must stay thin — they orchestrate by calling
into domains/, exactly as API views do. Business logic in a task body is the
same violation as business logic in a view.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.dev")

app = Celery("app")

# All Celery settings are read from Django settings under the CELERY_ prefix.
app.config_from_object("django.conf:settings", namespace="CELERY")

app.autodiscover_tasks(["tasks"], related_name="demo")

app.conf.beat_schedule = {
    "heartbeat-every-minute": {
        "task": "tasks.demo.heartbeat",
        "schedule": 60.0,
    },
}
```

`backend/config/__init__.py` — replace the empty file with:

```python
"""Ensure the Celery app is loaded when Django starts, so shared_task works."""

from .celery import app as celery_app

__all__ = ("celery_app",)
```

Create `backend/tasks/__init__.py` (empty) and `backend/tasks/demo.py`:

```python
"""Demonstration tasks proving worker and beat are wired correctly.

These exist to satisfy Phase 1's acceptance criteria and to model the shape of a
task. Delete them once real tasks exist.
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(name="tasks.demo.echo")
def echo(message: str) -> str:
    """Return the message, so an on-demand task can be observed end to end."""
    logger.info("demo echo task received: %s", message)
    return f"echo: {message}"


@shared_task(name="tasks.demo.heartbeat")
def heartbeat() -> str:
    """Fire on a schedule, so beat can be observed in the logs."""
    logger.info("celery beat heartbeat")
    return "heartbeat ok"
```

- [ ] **Step 4: Run the test to verify it passes**

```bash
uv run pytest tasks/ -v
```

Expected: 6 passed.

- [ ] **Step 4b: Re-enable `tasks` in the import contracts**

Task 6 had to exclude `tasks` from import-linter's `root_packages` because the package did
not exist yet, and made the layers contract treat it as optional (`api | (tasks)`). Now that
`backend/tasks/` exists, restore full enforcement in `backend/pyproject.toml`:

- Add `"tasks"` to `root_packages`, giving
  `root_packages = ["domains", "api", "integrations", "config", "tasks"]`
- Change the layers contract back to `layers = ["api | tasks", "domains"]` (drop the
  parentheses that marked it optional)

Then prove the contract actually covers `tasks` now — temporarily add
`from tasks.demo import echo` to `backend/domains/health/services.py`, run
`uv run pytest tests/test_architecture.py -v`, and confirm it FAILS naming the
`domains -> tasks` import. Remove the line and confirm it passes again.

This step is not optional. Without it the layering rule silently stops covering the task
layer, which is one of the two layers it exists to constrain.

- [ ] **Step 5: Run the full backend suite, including the architecture contract**

```bash
uv run pytest -v
```

Expected: all pass. The architecture test must still pass — `tasks/` importing `celery` is
permitted; `domains/` importing `tasks` is not.

- [ ] **Step 6: Commit**

```bash
git add backend/config/celery.py backend/config/__init__.py backend/tasks/
git commit -m "feat: add Celery application with demo and scheduled heartbeat tasks"
```

---

### Task 9: Compose — PostgreSQL, Redis, backend, worker, beat

**Files:**
- Modify: `compose.yaml` (replace the Task 1 version with the full file below)

**Interfaces:**
- Consumes: `.env` (from `.env.example`, Task 1), `compose.yaml` with postgres and redis
  (Task 1), `backend/Dockerfile` (Task 7).
- Produces: the `postgres`, `redis`, `backend`, `celery-worker`, and `celery-beat` services.
  Task 12 appends `frontend` and `website`.

- [ ] **Step 1: Replace `compose.yaml` with the full version**

The `postgres` and `redis` definitions are unchanged from Task 1; this adds the
`x-backend-env` anchor and the three application services.

```yaml
name: project-template

x-backend-env: &backend-env
  DJANGO_SETTINGS_MODULE: ${DJANGO_SETTINGS_MODULE:-config.settings.dev}
  DJANGO_SECRET_KEY: ${DJANGO_SECRET_KEY}
  DJANGO_DEBUG: ${DJANGO_DEBUG:-True}
  DJANGO_ALLOWED_HOSTS: ${DJANGO_ALLOWED_HOSTS}
  POSTGRES_DB: ${POSTGRES_DB}
  POSTGRES_USER: ${POSTGRES_USER}
  POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
  POSTGRES_HOST: ${POSTGRES_HOST:-postgres}
  POSTGRES_PORT: ${POSTGRES_PORT:-5432}
  REDIS_URL: ${REDIS_URL}
  CELERY_BROKER_URL: ${CELERY_BROKER_URL}
  CELERY_RESULT_BACKEND: ${CELERY_RESULT_BACKEND}

services:
  postgres:
    image: postgres:18-alpine
    environment:
      POSTGRES_DB: ${POSTGRES_DB}
      POSTGRES_USER: ${POSTGRES_USER}
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      # postgres:18 sets PGDATA to /var/lib/postgresql/18/docker, so the volume
      # must mount the parent. Mounting /var/lib/postgresql/data persists nothing.
      - postgres-data:/var/lib/postgresql
    ports:
      # Bound to loopback: the dev credentials are weak by design, so the
      # database must not be reachable from the local network.
      - "127.0.0.1:${POSTGRES_PORT_HOST:-5432}:5432"
    healthcheck:
      # -d and -U make this fail correctly when the role or database is wrong,
      # rather than reporting healthy against the default postgres database.
      test: ["CMD-SHELL", "pg_isready -U ${POSTGRES_USER} -d ${POSTGRES_DB}"]
      interval: 5s
      timeout: 5s
      retries: 10
      start_period: 10s

  redis:
    image: redis:8-alpine
    ports:
      # Redis has no authentication configured; loopback only.
      - "127.0.0.1:${REDIS_PORT_HOST:-6379}:6379"
    healthcheck:
      test: ["CMD", "redis-cli", "ping"]
      interval: 5s
      timeout: 3s
      retries: 10

  backend:
    build:
      context: ./backend
    environment:
      <<: *backend-env
      # The ONLY service that migrates. See backend/entrypoint.sh.
      RUN_MIGRATIONS: "true"
    volumes:
      - ./backend:/app
      # Anonymous volume keeps the image's virtualenv from being shadowed by
      # the bind mount, which would otherwise hide every installed dependency.
      - /app/.venv
    ports:
      # Loopback only: DEBUG=True leaks tracebacks and settings. Drop the
      # 127.0.0.1 prefix only if you deliberately need LAN access.
      - "127.0.0.1:${BACKEND_PORT:-8000}:8000"
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    healthcheck:
      test:
        - CMD-SHELL
        - >-
          python -c "import urllib.request,sys;
          sys.exit(0 if urllib.request.urlopen('http://localhost:8000/api/v1/health/',
          timeout=3).status in (200,503) else 1)"
      interval: 10s
      timeout: 5s
      retries: 6
      start_period: 30s

  celery-worker:
    build:
      context: ./backend
    environment: *backend-env
    command: celery -A config worker --loglevel=info
    volumes:
      - ./backend:/app
      - /app/.venv
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy
    healthcheck:
      test: ["CMD-SHELL", "celery -A config inspect ping -d celery@$$HOSTNAME"]
      interval: 15s
      timeout: 10s
      retries: 5
      start_period: 30s

  celery-beat:
    build:
      context: ./backend
    environment: *backend-env
    command: celery -A config beat --loglevel=info
    volumes:
      - ./backend:/app
      - /app/.venv
    depends_on:
      postgres:
        condition: service_healthy
      redis:
        condition: service_healthy

volumes:
  postgres-data:
```

> The `entrypoint.sh` runs `migrate` for every service built from the backend image,
> including the worker and beat. That is intentional and harmless — migrations are
> idempotent — and it means no service can start against an unmigrated database.

- [ ] **Step 2: Validate the Compose file parses**

```bash
docker compose config --quiet
```

Expected: no output, exit code 0. Any error here is a YAML or variable-substitution
problem; fix before starting services.

- [ ] **Step 3: Start the stack and verify all five services become healthy**

```bash
docker compose up -d --build
docker compose ps
```

Expected: `postgres`, `redis`, `backend`, and `celery-worker` show `healthy`; `celery-beat`
shows `running`. If `backend` is unhealthy, check `docker compose logs backend`.

- [ ] **Step 4: Verify the health endpoint reports everything up**

```bash
curl -s http://localhost:8000/api/v1/health/
```

Expected exactly:

```json
{"healthy":true,"components":{"database":true,"redis":true,"celery":true}}
```

If `celery` is `false`, the worker is not answering pings — check
`docker compose logs celery-worker`.

- [ ] **Step 5: Verify the demo task runs on the worker**

```bash
docker compose exec backend python -c "from tasks.demo import echo; print(echo.delay('from-compose').get(timeout=10))"
```

Expected: `echo: from-compose`.

- [ ] **Step 6: Verify beat fires the scheduled task**

Wait 60 seconds, then:

```bash
docker compose logs celery-worker | grep "heartbeat"
```

Expected: at least one line containing `celery beat heartbeat`.

- [ ] **Step 7: Commit**

```bash
git add compose.yaml
git commit -m "feat: add Compose services for postgres, redis, backend, worker, and beat"
```

---

### Task 10: React frontend rendering live health data

**Files:**
- Create: `frontend/package.json`
- Create: `frontend/tsconfig.json`
- Create: `frontend/vite.config.ts`
- Create: `frontend/vitest.config.ts`
- Create: `frontend/index.html`
- Create: `frontend/src/main.tsx`
- Create: `frontend/src/App.tsx`
- Create: `frontend/src/api/health.ts`
- Test: `frontend/src/api/health.test.ts`, `frontend/src/App.test.tsx`

**Interfaces:**
- Consumes: `GET /api/v1/health/` from Task 5; `VITE_API_BASE_URL` from Task 1.
- Produces:
  - `HealthReport` TypeScript type — `{ healthy: boolean; components: { database: boolean; redis: boolean; celery: boolean } }`
  - `fetchHealth(): Promise<HealthReport>` from `src/api/health.ts`
  - `<App />` default export from `src/App.tsx`, rendering one `<li data-testid="component-{name}">` per component.

- [ ] **Step 1: Create `frontend/package.json`**

```json
{
  "name": "frontend",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite --host 0.0.0.0",
    "build": "tsc --noEmit && vite build",
    "preview": "vite preview --host 0.0.0.0",
    "typecheck": "tsc --noEmit",
    "lint": "eslint .",
    "test": "vitest run",
    "test:e2e": "playwright test"
  },
  "dependencies": {
    "react": "^19.2.8",
    "react-dom": "^19.2.8"
  },
  "devDependencies": {
    "@playwright/test": "^1.61.1",
    "@testing-library/dom": "^10.4.0",
    "@testing-library/jest-dom": "^6.6.3",
    "@testing-library/react": "^16.1.0",
    "@types/react": "^19.0.0",
    "@types/react-dom": "^19.0.0",
    "@vitejs/plugin-react": "^5.0.0",
    "eslint": "^9.17.0",
    "jsdom": "^26.0.0",
    "typescript": "^6.0.2",
    "vite": "^8.1.5",
    "vitest": "^4.1.10"
  }
}
```

- [ ] **Step 2: Create the TypeScript and Vite configuration**

`frontend/tsconfig.json`:

```json
{
  "compilerOptions": {
    "target": "ES2022",
    "lib": ["ES2022", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "moduleResolution": "bundler",
    "jsx": "react-jsx",
    "strict": true,
    "noEmit": true,
    "skipLibCheck": true,
    "esModuleInterop": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "types": ["vite/client", "vitest/globals", "@testing-library/jest-dom"]
  },
  "include": ["src", "e2e"]
}
```

`frontend/vite.config.ts`:

```typescript
import react from '@vitejs/plugin-react'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react()],
  server: {
    host: '0.0.0.0',
    port: 5173,
    // Docker bind mounts on Windows do not deliver inotify events reliably.
    // Polling costs CPU but is the difference between HMR working and not.
    watch: { usePolling: true, interval: 300 },
  },
})
```

`frontend/vitest.config.ts`:

```typescript
import { defineConfig } from 'vitest/config'

export default defineConfig({
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test-setup.ts'],
    // Playwright specs live in e2e/ and are run by a different runner.
    exclude: ['**/node_modules/**', 'e2e/**'],
  },
})
```

`frontend/src/test-setup.ts`:

```typescript
import '@testing-library/jest-dom/vitest'
```

- [ ] **Step 3: Write the failing tests**

`frontend/src/api/health.test.ts`:

```typescript
import { afterEach, describe, expect, it, vi } from 'vitest'

import { fetchHealth } from './health'

afterEach(() => {
  vi.unstubAllGlobals()
  vi.unstubAllEnvs()
})

describe('fetchHealth', () => {
  it('returns the parsed report when the API responds 200', async () => {
    const payload = {
      healthy: true,
      components: { database: true, redis: true, celery: true },
    }
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: true, status: 200, json: async () => payload }),
    )

    await expect(fetchHealth()).resolves.toEqual(payload)
  })

  it('returns the parsed report when the API responds 503, since a degraded system still reports', async () => {
    const payload = {
      healthy: false,
      components: { database: true, redis: false, celery: true },
    }
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: false, status: 503, json: async () => payload }),
    )

    await expect(fetchHealth()).resolves.toEqual(payload)
  })

  it('throws when the network call fails outright', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('network down')))

    await expect(fetchHealth()).rejects.toThrow('network down')
  })

  it('requests the configured API base URL', async () => {
    const spy = vi.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ healthy: true, components: { database: true, redis: true, celery: true } }),
    })
    vi.stubGlobal('fetch', spy)

    await fetchHealth()

    expect(spy).toHaveBeenCalledWith(expect.stringContaining('/api/v1/health/'), expect.anything())
  })
})
```

`frontend/src/App.test.tsx`:

```tsx
import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import App from './App'
import * as healthApi from './api/health'

afterEach(() => {
  vi.restoreAllMocks()
})

describe('App', () => {
  it('renders each component status once the report loads', async () => {
    vi.spyOn(healthApi, 'fetchHealth').mockResolvedValue({
      healthy: true,
      components: { database: true, redis: true, celery: true },
    })

    render(<App />)

    await waitFor(() => {
      expect(screen.getByTestId('component-database')).toHaveTextContent('up')
    })
    expect(screen.getByTestId('component-redis')).toHaveTextContent('up')
    expect(screen.getByTestId('component-celery')).toHaveTextContent('up')
    expect(screen.getByTestId('overall-status')).toHaveTextContent('Healthy')
  })

  it('shows which component is down when the system is degraded', async () => {
    vi.spyOn(healthApi, 'fetchHealth').mockResolvedValue({
      healthy: false,
      components: { database: true, redis: false, celery: true },
    })

    render(<App />)

    await waitFor(() => {
      expect(screen.getByTestId('component-redis')).toHaveTextContent('down')
    })
    expect(screen.getByTestId('overall-status')).toHaveTextContent('Degraded')
  })

  it('shows an error state when the backend is unreachable', async () => {
    vi.spyOn(healthApi, 'fetchHealth').mockRejectedValue(new Error('network down'))

    render(<App />)

    await waitFor(() => {
      expect(screen.getByTestId('overall-status')).toHaveTextContent('Unreachable')
    })
  })
})
```

- [ ] **Step 4: Run the tests to verify they fail**

```bash
cd frontend && pnpm install && pnpm test
```

Expected: FAIL — cannot resolve `./health` and `./App`.

- [ ] **Step 5: Write the implementation**

`frontend/src/api/health.ts`:

```typescript
export interface HealthComponents {
  database: boolean
  redis: boolean
  celery: boolean
}

export interface HealthReport {
  healthy: boolean
  components: HealthComponents
}

// Resolved by the BROWSER, so it must be a host-published URL, never a Compose
// service name. See .env.example for why this differs from INTERNAL_API_BASE_URL.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

/**
 * Fetch the system health report.
 *
 * A 503 is a valid, meaningful response here — the system is reachable and
 * telling us it is degraded — so only a transport failure rejects.
 */
export async function fetchHealth(): Promise<HealthReport> {
  const response = await fetch(`${API_BASE_URL}/api/v1/health/`, {
    headers: { Accept: 'application/json' },
  })
  return (await response.json()) as HealthReport
}
```

`frontend/src/App.tsx`:

```tsx
import { useEffect, useState } from 'react'

import { fetchHealth, type HealthReport } from './api/health'

type Status = 'loading' | 'loaded' | 'error'

export default function App() {
  const [report, setReport] = useState<HealthReport | null>(null)
  const [status, setStatus] = useState<Status>('loading')

  useEffect(() => {
    let cancelled = false
    fetchHealth()
      .then((result) => {
        if (cancelled) return
        setReport(result)
        setStatus('loaded')
      })
      .catch(() => {
        if (cancelled) return
        setStatus('error')
      })
    return () => {
      cancelled = true
    }
  }, [])

  const overall =
    status === 'error' ? 'Unreachable' : report?.healthy ? 'Healthy' : status === 'loading' ? 'Checking…' : 'Degraded'

  return (
    <main>
      <h1>System status</h1>
      <p data-testid="overall-status">{overall}</p>
      {report && (
        <ul>
          {(Object.keys(report.components) as Array<keyof HealthReport['components']>).map((name) => (
            <li key={name} data-testid={`component-${name}`}>
              {name}: {report.components[name] ? 'up' : 'down'}
            </li>
          ))}
        </ul>
      )}
    </main>
  )
}
```

`frontend/src/main.tsx`:

```tsx
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'

import App from './App'

const container = document.getElementById('root')
if (!container) throw new Error('Root element #root not found')

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
)
```

`frontend/index.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Application</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

- [ ] **Step 6: Run the tests to verify they pass**

```bash
pnpm test
```

Expected: 7 passed (4 in `health.test.ts`, 3 in `App.test.tsx`).

- [ ] **Step 7: Verify types compile**

```bash
pnpm typecheck
```

Expected: no errors.

- [ ] **Step 8: Commit**

```bash
cd .. && git add frontend/
git commit -m "feat: add React frontend rendering live backend health status"
```

---

### Task 11: Astro public website

**Files:**
- Create: `website/package.json`
- Create: `website/astro.config.mjs`
- Create: `website/tsconfig.json`
- Create: `website/src/layouts/Base.astro`
- Create: `website/src/pages/index.astro`

**Interfaces:**
- Consumes: `PUBLIC_APP_URL` from Task 1 (to link to the React app).
- Produces: a landing page served at `http://localhost:4321/`.

- [ ] **Step 1: Create `website/package.json`**

TypeScript is pinned to 6.x here and must stay there — `astro check` cannot run under
TypeScript 7, which has no stable programmatic API. See the spec amendment.

```json
{
  "name": "website",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "astro dev --host 0.0.0.0",
    "build": "astro build",
    "preview": "astro preview --host 0.0.0.0",
    "check": "astro check"
  },
  "dependencies": {
    "astro": "^7.1.3"
  },
  "devDependencies": {
    "@astrojs/check": "^0.9.4",
    "typescript": "^6.0.2"
  }
}
```

- [ ] **Step 2: Create the configuration**

`website/astro.config.mjs`:

```javascript
import { defineConfig } from 'astro/config'

export default defineConfig({
  server: {
    host: '0.0.0.0',
    port: 4321,
  },
  vite: {
    server: {
      // Docker bind mounts on Windows do not deliver inotify events reliably.
      watch: { usePolling: true, interval: 300 },
    },
  },
})
```

`website/tsconfig.json`:

```json
{
  "extends": "astro/tsconfigs/strict",
  "include": [".astro/types.d.ts", "**/*"],
  "exclude": ["dist"]
}
```

- [ ] **Step 3: Create the pages**

`website/src/layouts/Base.astro`:

```astro
---
interface Props {
  title: string
}

const { title } = Astro.props
---

<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>{title}</title>
  </head>
  <body>
    <slot />
  </body>
</html>
```

`website/src/pages/index.astro`:

```astro
---
import Base from '../layouts/Base.astro'

// Resolved at build time from the environment; see .env.example.
const appUrl = import.meta.env.PUBLIC_APP_URL ?? 'http://localhost:5173'
---

<Base title="Project Template">
  <main>
    <h1>Project Template</h1>
    <p>
      Replace this page with the product's public website. This placeholder exists to prove the
      Astro service builds and serves.
    </p>
    <a href={appUrl} data-testid="app-link">Open the application</a>
  </main>
</Base>
```

- [ ] **Step 4: Verify the site type-checks and builds**

```bash
cd website && pnpm install && pnpm check && pnpm build
```

Expected: `astro check` reports 0 errors; `astro build` writes to `website/dist/`.

If `astro check` fails with an error about the TypeScript compiler API, TypeScript has been
resolved to 7.x. Confirm with `pnpm why typescript` and pin back to `^6.0.2`.

- [ ] **Step 5: Commit**

```bash
cd .. && git add website/
git commit -m "feat: add Astro public website with placeholder landing page"
```

---

### Task 12: Containerise the frontend and website, complete Compose

**Files:**
- Create: `frontend/Dockerfile`, `frontend/.dockerignore`
- Create: `website/Dockerfile`, `website/.dockerignore`
- Modify: `compose.yaml` (append two services)

**Interfaces:**
- Consumes: `compose.yaml` from Task 9; the two applications from Tasks 10 and 11.
- Produces: all seven services running under one `docker compose up`.

- [ ] **Step 1: Create the two `.dockerignore` files**

Both `frontend/.dockerignore` and `website/.dockerignore` get identical content:

```dockerignore
node_modules/
dist/
.astro/
playwright-report/
test-results/
.git/

# Never bake secrets into the image. COPY . /app would otherwise pick these up.
.env
.env.*
```

- [ ] **Step 2: Create `frontend/Dockerfile`**

```dockerfile
# syntax=docker/dockerfile:1
FROM node:26-slim

# Debian slim, not Alpine: musl breaks native builds and Playwright does not
# support Alpine.
ENV PNPM_HOME=/pnpm \
    PATH="/pnpm:$PATH"
# node:26-slim no longer bundles corepack. Pinned, like every other tool here.
RUN npm install -g corepack@0.33.0 && corepack enable

WORKDIR /app

COPY package.json pnpm-lock.yaml* pnpm-workspace.yaml* ./
RUN --mount=type=cache,id=pnpm,target=/pnpm/store \
    pnpm install --frozen-lockfile

COPY . /app

EXPOSE 5173

CMD ["pnpm", "dev"]
```

- [ ] **Step 3: Create `website/Dockerfile`**

```dockerfile
# syntax=docker/dockerfile:1
FROM node:26-slim

ENV PNPM_HOME=/pnpm \
    PATH="/pnpm:$PATH"
# node:26-slim no longer bundles corepack. Pinned, like every other tool here.
RUN npm install -g corepack@0.33.0 && corepack enable

WORKDIR /app

COPY package.json pnpm-lock.yaml* pnpm-workspace.yaml* ./
RUN --mount=type=cache,id=pnpm,target=/pnpm/store \
    pnpm install --frozen-lockfile

COPY . /app

EXPOSE 4321

CMD ["pnpm", "dev"]
```

- [ ] **Step 4: Append the two services to `compose.yaml`**

Insert immediately before the top-level `volumes:` key:

```yaml
  frontend:
    build:
      context: ./frontend
    environment:
      VITE_API_BASE_URL: ${VITE_API_BASE_URL}
    volumes:
      - ./frontend:/app
      # Anonymous volume protects the image's node_modules from the bind mount.
      - /app/node_modules
    ports:
      - "127.0.0.1:${FRONTEND_PORT:-5173}:5173"
    depends_on:
      backend:
        condition: service_healthy

  website:
    build:
      context: ./website
    # Astro writes .astro/dev.json as a lock naming the dev-server PID. It lives
    # in the bind-mounted source, so it survives the container that wrote it and
    # blocks the next start with "Another astro dev server is already running".
    # In a container the lock is always stale, so clear it first. Do NOT use
    # `astro dev --force` instead: PIDs collide across container lifecycles, so
    # Astro reads the recorded PID, finds it live (itself), and kills itself.
    command: sh -c "rm -f .astro/dev.json && pnpm dev"
    environment:
      PUBLIC_APP_URL: ${PUBLIC_APP_URL}
      PUBLIC_SITE_URL: ${PUBLIC_SITE_URL}
    volumes:
      - ./website:/app
      - /app/node_modules
    ports:
      - "127.0.0.1:${WEBSITE_PORT:-4321}:4321"
```

- [ ] **Step 5: Bring up the full stack and verify all seven services**

```bash
docker compose down -v
docker compose up -d --build
docker compose ps
```

Expected: seven services listed; `postgres`, `redis`, `backend`, `celery-worker` healthy;
`celery-beat`, `frontend`, `website` running.

- [ ] **Step 6: Verify each surface responds**

```bash
curl -s http://localhost:8000/api/v1/health/
curl -s -o /dev/null -w "frontend:%{http_code}\n" http://localhost:5173/
curl -s -o /dev/null -w "website:%{http_code}\n" http://localhost:4321/
```

Expected: the health JSON with `"healthy":true`, then `frontend:200` and `website:200`.

- [ ] **Step 7: Commit**

```bash
git add frontend/Dockerfile frontend/.dockerignore website/Dockerfile website/.dockerignore compose.yaml frontend/pnpm-lock.yaml website/pnpm-lock.yaml
git commit -m "feat: containerise frontend and website, completing the seven-service stack"
```

---

### Task 13: Playwright smoke test

**Files:**
- Create: `frontend/playwright.config.ts`
- Test: `frontend/e2e/health.spec.ts`

**Interfaces:**
- Consumes: the running stack from Task 12; `data-testid` attributes defined in Task 10.
- Produces: `pnpm test:e2e` in `frontend/`, asserting the real rendered page shows live data.

- [ ] **Step 1: Create `frontend/playwright.config.ts`**

```typescript
import { defineConfig, devices } from '@playwright/test'

// Runs against the already-running Compose stack rather than starting its own
// server — the point of this test is to prove the real wiring works.
const BASE_URL = process.env.PLAYWRIGHT_BASE_URL ?? 'http://localhost:5173'

export default defineConfig({
  testDir: './e2e',
  timeout: 30_000,
  expect: { timeout: 10_000 },
  reporter: 'list',
  use: {
    baseURL: BASE_URL,
    trace: 'on-first-retry',
  },
  projects: [{ name: 'chromium', use: { ...devices['Desktop Chrome'] } }],
})
```

- [ ] **Step 2: Write the smoke test**

`frontend/e2e/health.spec.ts`:

```typescript
import { expect, test } from '@playwright/test'

test('the app renders live health data from the real backend', async ({ page }) => {
  await page.goto('/')

  await expect(page.getByRole('heading', { name: 'System status' })).toBeVisible()

  // Against a healthy stack every component reports up. This is the assertion
  // that proves the whole chain — browser → Vite → Django → Postgres/Redis/Celery.
  await expect(page.getByTestId('overall-status')).toHaveText('Healthy')
  await expect(page.getByTestId('component-database')).toContainText('up')
  await expect(page.getByTestId('component-redis')).toContainText('up')
  await expect(page.getByTestId('component-celery')).toContainText('up')
})
```

- [ ] **Step 3: Install browsers and run the test**

With the stack from Task 12 running:

```bash
cd frontend
pnpm exec playwright install --with-deps chromium
pnpm test:e2e
```

Expected: 1 passed.

If `component-celery` reports `down`, the worker is not responding — the test is correct
and the stack is at fault. Check `docker compose logs celery-worker`.

- [ ] **Step 4: Commit**

```bash
cd .. && git add frontend/playwright.config.ts frontend/e2e/ frontend/package.json
git commit -m "test: add Playwright smoke test asserting end-to-end health rendering"
```

---

### Task 14: One-command test suite

**Files:**
- Create: `scripts/test.sh`
- Create: `scripts/test.ps1`

**Interfaces:**
- Consumes: every test target created so far.
- Produces: `scripts/test.sh` and `scripts/test.ps1`, the commands `AGENTS.md` references
  in its definition of done.

- [ ] **Step 1: Create `scripts/test.sh`**

```bash
#!/usr/bin/env bash
# Full quality gate. Requires the Compose stack to be running:
#   docker compose up -d
#
# Exits non-zero on the first failure so CI (Phase 5) and agents get a clear signal.
set -euo pipefail

cd "$(dirname "$0")/.."

echo "==> backend: ruff"
docker compose exec -T backend ruff check .

echo "==> backend: ruff format check"
docker compose exec -T backend ruff format --check .

echo "==> backend: mypy"
docker compose exec -T backend mypy .

echo "==> backend: pytest (includes architecture contracts)"
docker compose exec -T backend pytest -v

echo "==> frontend: typecheck"
docker compose exec -T frontend pnpm typecheck

echo "==> frontend: vitest"
docker compose exec -T frontend pnpm test

echo "==> website: astro check"
docker compose exec -T website pnpm check

echo "==> website: build"
docker compose exec -T website pnpm build

echo "==> frontend: playwright smoke test"
(cd frontend && pnpm test:e2e)

echo ""
echo "All checks passed."
```

- [ ] **Step 2: Create `scripts/test.ps1`**

```powershell
# Full quality gate. Requires the Compose stack to be running:
#   docker compose up -d
$ErrorActionPreference = 'Stop'

Set-Location (Join-Path $PSScriptRoot '..')

function Invoke-Step {
    param([string]$Name, [scriptblock]$Action)
    Write-Host "==> $Name"
    & $Action
    if ($LASTEXITCODE -ne 0) { throw "$Name failed with exit code $LASTEXITCODE" }
}

Invoke-Step 'backend: ruff'          { docker compose exec -T backend ruff check . }
Invoke-Step 'backend: ruff format'   { docker compose exec -T backend ruff format --check . }
Invoke-Step 'backend: mypy'          { docker compose exec -T backend mypy . }
Invoke-Step 'backend: pytest'        { docker compose exec -T backend pytest -v }
Invoke-Step 'frontend: typecheck'    { docker compose exec -T frontend pnpm typecheck }
Invoke-Step 'frontend: vitest'       { docker compose exec -T frontend pnpm test }
Invoke-Step 'website: astro check'   { docker compose exec -T website pnpm check }
Invoke-Step 'website: build'         { docker compose exec -T website pnpm build }

Write-Host '==> frontend: playwright smoke test'
Push-Location frontend
try {
    pnpm test:e2e
    if ($LASTEXITCODE -ne 0) { throw "playwright failed with exit code $LASTEXITCODE" }
}
finally { Pop-Location }

Write-Host ''
Write-Host 'All checks passed.'
```

- [ ] **Step 3: Run the full suite and fix anything it surfaces**

With the stack running:

```bash
bash scripts/test.sh
```

Expected: every step passes, ending with `All checks passed.`

This is the first time `ruff format --check` and `mypy` run over the whole backend, so
expect formatting and annotation failures. Fix them:

```bash
docker compose exec -T backend ruff format .
docker compose exec -T backend ruff check --fix .
```

Then add any missing type annotations mypy reports and re-run until clean.

- [ ] **Step 4: Verify the PowerShell variant works**

```powershell
powershell -File scripts/test.ps1
```

Expected: same result. If `docker compose exec` reports a TTY error, confirm `-T` is
present on every invocation.

- [ ] **Step 5: Commit**

```bash
git add scripts/ backend/
git commit -m "chore: add one-command test suite for POSIX and PowerShell"
```

---

### Task 15: Agent workflow files

**Files:**
- Create: `AGENTS.md`
- Create: `sprint_status.md`
- Create: `sprint_history.md`

**Interfaces:**
- Consumes: the layering rule (Task 6), test commands (Task 14), the version pins from
  Global Constraints.
- Produces: the three documents coding agents read and maintain.

- [ ] **Step 1: Create `AGENTS.md`**

```markdown
# AGENTS.md

Rules for coding agents working in this repository. These are requirements, not
suggestions. A change that violates them is not done, regardless of whether it works.

## Required reading order

1. `sprint_status.md` — what the current priority is. Start here, every session.
2. This file — how work must be done.
3. `docs/` — the product PRD and any design specs.

## Architecture

### The layering rule

Imports flow in one direction only:

    api/  tasks/          delivery and orchestration
       ↓
    domains/              business logic
       ↑
    integrations/         infrastructure adapters (injected in, never imported by domains)

- `domains/**` must not import from `api/`, `tasks/`, `integrations/`, `django.http`,
  or `rest_framework`.
- `api/**` and `tasks/**` call into `domains/**`. Never the reverse.

This is enforced by `backend/tests/test_architecture.py`, which runs import-linter
against the contracts in `backend/pyproject.toml`. It will fail the build.

**Business rules live in `domains/`.** Not in views, serializers, Celery tasks, React
components, or middleware. Those layers orchestrate; they do not decide. If you find
yourself writing an `if` that encodes a business decision inside a view, it belongs in a
domain service.

`backend/domains/health/` is the worked example: a pure service that receives its
infrastructure probes as arguments, is unit-tested entirely with fakes, and is wired to
real probes at the delivery layer in `backend/api/v1/views.py`.

### The provider boundary rule

Business logic imports provider *interfaces*, never vendor SDKs. Billing logic must not
`import paystack`. Email workflows must not import a specific email provider's client.
Concrete providers live in `backend/integrations/` behind an interface the domain defines.

Paystack is the first payment provider, not the only one. Swapping providers must not
require touching a single domain module.

### Authorization

Authorization is enforced in the backend. Frontend route protection is a UX affordance and
is never the security control.

### Background processing

Celery task bodies are thin wrappers that call into `domains/`. Task failures must be
recorded and observable — never swallowed.

## Coding expectations

- Follow the existing patterns in the file you are editing.
- Prefer small, focused modules. A file that has grown to do several unrelated things
  should be split as part of the work that touches it.
- No environment-varying value is hardcoded. Read it from the environment and document it
  in `.env.example`.
- `config/settings/prod.py` fails loudly on missing secrets. Keep it that way.

## Testing

Every change ships tests. Business logic is tested through `domains/` with fakes, not
through the API.

Run the full gate before claiming a change is complete:

```bash
docker compose up -d
bash scripts/test.sh          # or: powershell -File scripts/test.ps1
```

This runs ruff, mypy, the backend suite (including architecture contracts), frontend
type-checking and unit tests, the website type-check and build, and the Playwright smoke
test.

## Git workflow

- Branch from `main`: `feat/<short-description>`, `fix/<short-description>`.
- Conventional Commits: `feat:`, `fix:`, `test:`, `chore:`, `docs:`, `refactor:`.
- No direct commits to `main`.
- Commit frequently; each commit should leave the suite green.

## Version pins

Some pins are deliberate and must not be casually bumped:

- **Django 5.2 LTS.** Not 6.x. Generated products do not merge from this template, so LTS
  is what spares each of them an individual major upgrade.
- **Both `frontend/` and `website/` pinned to TypeScript 6.x.** TypeScript 7 has no stable
  programmatic API, which breaks both `astro check` and `typescript-eslint`. Revisit when
  the ecosystem supports TypeScript 7.1.
- **ruff is pinned exactly.** It is pre-1.0 and lint rules shift between minor releases.

## Definition of done

A change is done when all of the following are true:

- [ ] The code works and follows the architecture rules above.
- [ ] Tests are written and `scripts/test.sh` passes in full.
- [ ] `.env.example` documents any new environment variable.
- [ ] `sprint_status.md` is updated to reflect the new state.

Updating `sprint_status.md` is part of implementing the change, not a follow-up chore.
```

- [ ] **Step 2: Create `sprint_status.md`**

```markdown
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

Phase 1 is complete. The next priority is Phase 2 — Identity and Access. Brainstorm and
write a spec for it before implementing.

## Completed

- Repository structure, `.env.example` environment contract, `.gitattributes`
- Django skeleton with per-environment settings split; production fails fast on missing secrets
- `health` domain — pure, probe-injected, unit-tested with fakes
- Concrete database, Redis, and Celery probes in `integrations/`
- `GET /api/v1/health/` returning 200 healthy / 503 degraded
- Layering rule enforced as a test via import-linter
- Backend container image (uv, migrate-on-start entrypoint)
- Celery application, demo task, scheduled heartbeat
- Seven-service Compose stack with healthchecks and dependency ordering
- React frontend rendering live health data
- Astro public website
- Playwright smoke test covering the full chain
- `scripts/test.sh` and `scripts/test.ps1`
- `AGENTS.md`, `sprint_status.md`, `sprint_history.md`

## Work in progress

None.

## Blockers

None.

## Acceptance conditions

- [x] `cp .env.example .env && docker compose up` brings all seven services healthy
- [x] `GET /api/v1/health/` returns database, Redis, and Celery status as JSON
- [x] The React app renders that health data via the configured API base URL
- [x] The Astro site serves a landing page
- [x] A demo Celery task runs on the worker; a scheduled task fires from beat
- [x] `scripts/test.sh` passes, including the import-linter contract test
- [x] `git log` shows a clean history

## Test status

All green. Run `bash scripts/test.sh` (or `powershell -File scripts/test.ps1`) with the
stack running.
```

- [ ] **Step 3: Create `sprint_history.md`**

```markdown
# Sprint History

Completed sprints, newest first. Append an entry when a sprint closes; never edit a past
entry to make it look tidier — the record of what went wrong is the useful part.

Each entry uses this structure:

    ## <Sprint name>
    **Dates:** YYYY-MM-DD to YYYY-MM-DD
    ### Scope completed
    ### Decisions made
    ### Problems encountered
    ### Deferred work
    ### Technical debt
    ### Lessons learned
    ### Recommended next steps

---

<!-- Entries begin below. Phase 1's entry is added when Phase 1 closes. -->
```

- [ ] **Step 4: Commit**

```bash
git add AGENTS.md sprint_status.md sprint_history.md
git commit -m "docs: add agent workflow files and sprint tracking"
```

---

### Task 16: Close out Phase 1

**Files:**
- Modify: `CLAUDE.md`
- Modify: `sprint_history.md`
- Modify: `sprint_status.md`

**Interfaces:**
- Consumes: everything above.
- Produces: an accurate `CLAUDE.md` and the Phase 1 history entry.

- [ ] **Step 1: Run the full acceptance check from a clean state**

```bash
docker compose down -v
cp .env.example .env
docker compose up -d --build
docker compose ps
curl -s http://localhost:8000/api/v1/health/
curl -s -o /dev/null -w "frontend:%{http_code}\n" http://localhost:5173/
curl -s -o /dev/null -w "website:%{http_code}\n" http://localhost:4321/
bash scripts/test.sh
```

Expected: seven services up, health JSON `"healthy":true`, both front ends `200`, and
`All checks passed.` Do not proceed until every one of these is true — this step is the
acceptance gate, and reporting Phase 1 complete without it passing is a false claim.

- [ ] **Step 2: Replace the "Current state" section of `CLAUDE.md`**

Replace the existing section with:

```markdown
## Current state

Phase 1 (Project Foundation) is complete. The repository contains a working walking
skeleton: seven Compose services, a layered Django backend with an enforced import
contract, a React frontend, an Astro website, Celery worker and beat, and a full test
suite.

Next: Phase 2 — Identity and Access. Read `sprint_status.md` for the current priority.
```

- [ ] **Step 3: Replace the "Planned commands" section of `CLAUDE.md`**

```markdown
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
docker compose exec backend pytest domains/health/tests/test_services.py -v   # one file
docker compose exec backend pytest domains/health/tests/test_services.py::test_report_is_immutable -v  # one test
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
cd frontend && pnpm test:e2e                  # Playwright, against the running stack
```
```

- [ ] **Step 4: Append the Phase 1 entry to `sprint_history.md`**

Add below the `<!-- Entries begin below. -->` comment. Fill in the bracketed items from
what actually happened during implementation — do not leave them as written here.

```markdown
## Phase 1 — Project Foundation

**Dates:** 2026-07-22 to [completion date]

### Scope completed

Repository structure, environment contract, seven-service Docker Compose stack,
layered Django backend with enforced import contracts, `health` domain and API endpoint,
Celery worker and beat with demo tasks, React frontend, Astro website, full test suite
across all three applications, and the agent workflow files.

### Decisions made

- **Django 5.2 LTS over 6.0.** Generated products do not merge from the template, so each
  would face an individual major upgrade within ~18 months under a non-LTS pin.
- **`website/` pinned to TypeScript 6.x.** TypeScript 7 has no stable programmatic API, so
  `astro check` cannot run under it. Revisit at Astro's TypeScript 7.1 support.
- **Celery used directly behind our own interface**, rather than Django 6's `django.tasks`.
  No official Celery backend exists for it (celery/celery#10062), and it is moot under 5.2.
- **Health domain receives probes by injection.** Makes the domain unit-testable with fakes
  and serves as the worked example of the layering rule.
- **Full-Docker dev loop** with polling-based file watching, rather than a hybrid host/Docker
  split. Keeps dev identical to CI and staging.

### Problems encountered

[Record what actually went wrong — the record of failures is the useful part.]

### Deferred work

- CI pipeline (GitHub Actions) — deferred to Phase 5.
- Template initialization script (`scripts/init`) — deferred to Phase 5, once the full set
  of placeholders across all phases is known.

### Technical debt

- `tasks/demo.py` and the `health` domain's demo status page are placeholders. The demo
  tasks should be deleted once real tasks exist.
- Polling-based file watching costs CPU. If it proves painful, the hybrid dev mode
  (infrastructure in Docker, applications on the host) is the documented fallback.

### Lessons learned

[Fill in from implementation.]

### Recommended next steps

Phase 2 — Identity and Access. Brainstorm and write a spec before implementing.
Authentication, user management, roles and permissions, protected APIs and frontend routes.
The `domains/` layering and the `integrations/` boundary established here are the patterns
Phase 2 should follow.
```

- [ ] **Step 5: Update `sprint_status.md` for Phase 2**

Change the header block to:

```markdown
# Sprint Status

**Active sprint:** None — Phase 1 closed, Phase 2 not yet started
**Spec:** To be written
```

Set "Current priority" to:

```markdown
## Current priority

Brainstorm and write the spec for Phase 2 — Identity and Access, then write its
implementation plan. Do not begin implementation before the spec is approved.
```

Move the Phase 1 "Completed" list into `sprint_history.md` (Step 4 already summarises it)
and leave "Completed" empty for the new sprint.

- [ ] **Step 6: Commit**

```bash
git add CLAUDE.md sprint_status.md sprint_history.md
git commit -m "docs: close out Phase 1 and hand off to Phase 2"
```

---

## Self-Review

**Spec coverage** — every section of the spec maps to a task:

| Spec section | Task(s) |
|---|---|
| §1 Repository and service topology | 1, 2, 9, 12 |
| §1 Compose services (seven) | 9, 12 |
| §1 The layering rule | 2 (contracts), 6 (enforcement) |
| §1 The `health` domain exemplar | 3, 4, 5 |
| §1 Git initialization | Done before this plan (commit `59d9542`) |
| §2 Settings split | 2 |
| §2 `.env.example` | 1 |
| §2 Cross-service URLs | 1, 10, 12 |
| §2 Startup ordering | 7 (entrypoint), 9 (healthchecks, `depends_on`) |
| §2 Windows file watching | 10 (Vite polling), 11 (Astro polling) |
| §3 Backend pytest + import-linter | 2, 3, 4, 5, 6, 8 |
| §3 Frontend vitest + Playwright | 10, 13 |
| §3 Website `astro check` + build | 11, 14 |
| §3 ruff, mypy, eslint, tsc | 2, 10, 14 |
| §3 `scripts/test.sh` | 14 |
| §4 `AGENTS.md` | 15 |
| §4 `sprint_status.md` | 15, 16 |
| §4 `sprint_history.md` | 15, 16 |
| §4 `CLAUDE.md` update | 16 |
| Acceptance conditions 1–7 | 16 Step 1 |

No gaps.

**Known deviations from the spec, deliberate:**

- The spec's file structure listed `integrations/` as empty in Phase 1. The plan adds
  `integrations/probes.py`, because the health probes are infrastructure adapters and
  belong there rather than in the domain or the view. This strengthens the exemplar
  rather than expanding scope.
- The spec did not mention `django-cors-headers`. It is required for the browser-based
  frontend to call the backend across ports, so it is included in Task 2.
- The spec listed `eslint` for the frontend. Task 10 installs it and `package.json`
  exposes `pnpm lint`, but no ESLint config file is created and `scripts/test.sh` does not
  run it — configuring a flat-config ESLint setup is meaningful work with no Phase 1
  acceptance criterion behind it. Flagged here rather than silently dropped.
