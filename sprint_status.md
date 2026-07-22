# Sprint Status

**Active sprint:** Phase 2 — Identity and Access
**Spec:** `.superpowers/sdd/` (per-task briefs and reports)

## Objective

Phase 1 delivered a walking skeleton: all seven Compose services boot healthy, and a
single health check flows end to end from the React app through the layered Django
backend to PostgreSQL, Redis, and Celery. See `sprint_history.md` for the full Phase 1
record. Phase 2 adds authentication, organizations, and RBAC on top of that skeleton.

## Current priority

Task 7 (cookie-based JWT authentication) is complete. Move on to Task 8 per
`.superpowers/sdd/task-8-brief.md`.

## Completed

- Task 1: Replaced Django's default `auth.User` with `domains.accounts.models.User`,
  an email-identified custom user model (`AUTH_USER_MODEL = "accounts.User"`).
  New registrants are inactive/unverified until email verification (a later task);
  operator-created superusers are active immediately. See
  `.superpowers/sdd/task-1-report.md` for full detail. This required destroying the
  Phase 1 database volume (`docker compose down -v`) — Django cannot swap
  `AUTH_USER_MODEL` on a database already migrated with `auth.User`.
- Tasks 2-6: password/verification tokens, authentication/password services,
  registration and verification, the email provider boundary, and the shared API
  foundation (error envelope, pagination, OpenAPI). See
  `.superpowers/sdd/task-{2..6}-report.md`.
- Task 7: Added cookie-based JWT authentication. `djangorestframework-simplejwt`
  (5.5.1) issues short-lived (15 min) access and long-lived (14 day) refresh tokens,
  with `ROTATE_REFRESH_TOKENS`/`BLACKLIST_AFTER_ROTATION` so logout genuinely revokes
  a session. `api.v1.authentication.CookieJWTAuthentication` reads the access token
  from the `access` httpOnly cookie only — the `Authorization` header is never
  consulted, closing the XSS token-exfiltration path. All token/cookie logic lives in
  `api/v1/`; `domains.accounts` remains unaware tokens or cookies exist. Cookie names,
  lifetimes, `SameSite`, and `Secure` are environment-driven (see `.env.example`) for
  Task 8's cookie-setting views to consume. `rest_framework_simplejwt.token_blacklist`
  is installed and migrated. See `.superpowers/sdd/task-7-report.md` for full detail.

Phase 1's completed work is recorded in `sprint_history.md`.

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
- [x] `git log` shows a clean history — no merge conflicts or fixups needed

## Test status

`scripts/test.sh` (and `scripts/test.ps1`) pass against the seven-service stack, verified
from a clean `docker compose down -v` state as part of Phase 1 close-out (Task 16).

```bash
docker compose up -d
bash scripts/test.sh          # or: powershell -File scripts/test.ps1
```
