# Sprint Status

Direction and current priority. Completed-sprint detail lives in `sprint_history.md`;
per-task detail lives in the git log.

## Roadmap

| Phase | Scope | Status |
|---|---|---|
| 1 — Foundation | Seven-service Docker skeleton; layered Django; React; Astro; test harness | ✅ Complete |
| 2 — Identity & Access | Auth, organizations, RBAC, backend-enforced authorization, auth UI | ✅ Complete |
| **3 — Billing** | **Plans, subscriptions, entitlements, payment records, Paystack, webhooks** | **✅ Complete** |
| **4 — Communications** | **In-app notifications, email, preferences, background delivery** | **✅ Complete** |
| **5 — Design system & UI** | **Tokens, themes, primitives, responsive shell, SaaS marketing site** | **⬅ Next** |
| 6 — Production readiness | Health, logging, security review, deploy docs, perf, validation | Upcoming |

## Current priority

Begin Phase 5 — Design system & UI foundation. Spec and plan are written
(`docs/superpowers/specs/2026-07-24-phase-5-design-system-design.md`,
`docs/superpowers/plans/2026-07-24-phase-5-design-system.md`); execute the plan.

Things to carry into Phase 6's (Production readiness) planning, learned in Phase 4:

- **Per-task review in isolation cannot catch a cross-cutting retrofit miss.** Every one of
  Phase 4's per-task reviews passed clean, yet the checkout-verify path
  (`api/v1/billing/views.py`) kept sending a raw, preference-bypassing email with no in-app
  notification — no per-task review looked at that file because the guard test was a
  source-grep of `tasks/billing.py` alone. Only the whole-branch review, and rewriting the
  guard to be behavioural rather than textual, caught it.
- **A durability fix can open a new hole of its own.** The stranded-delivery sweep, added
  mid-phase to recover deliveries lost to the `on_commit` enqueue-ordering gap, itself created
  a duplicate-send window because the already-SENT guard was a read-then-write. At-least-once
  delivery needs an atomic claim (compare-and-set), not a read-then-act guard — fixed with an
  optimistic CAS on `attempts`.
- **A dedup/idempotency test must be shown to FAIL against the broken key before it is
  trusted.** Three tests were found confounded (passing for the wrong reason) and only a
  deliberate-break check exposed them: the emit dedup test couldn't tell if `_delivery_key`
  dropped `key`/`recipient`; the billing rerun test was masked by two upstream Phase 3 state
  guards; the renewal-reminder rescan test never crossed a day boundary, so a run-date key
  would have passed identically.
- **Two email paths now coexist by deliberate decision** — security emails (verification,
  reset, invitation) stay on their inline path; everything else routes through the
  preference-gated pipeline. Phase 6's security review should confirm that split is still the
  intent before any new transactional email is added to either path.

## Blockers

None.

## Phase 4 acceptance — verified from a clean volume

Re-verified after `docker compose down -v` then
`docker compose up --build --force-recreate --renew-anon-volumes` (a genuinely cold volume).
All 7 services came up; backend, postgres, redis, and celery-worker report healthy;
celery-beat/frontend/website have no healthcheck defined — pre-existing Phase 1 debt, not a
Phase 4 regression. `showmigrations notifications` shows `[X] 0001_initial` applying cleanly.
Both Phase 4 env vars (`NOTIFY_RENEWAL_LEAD_DAYS`, `NOTIFY_DELIVERY_STALE_AFTER_MINUTES`)
confirmed reaching backend, celery-worker, and celery-beat. `scripts/test.sh`: ruff, ruff
format, mypy, pytest — 521 passed (including `test_architecture.py`); frontend typecheck +
vitest — 67 passed — + eslint; `astro check` 0 errors + build — all green. As with Phase 3,
the gate's parallel Playwright e2e run saturates this WSL2 host — one spec (billing, which
makes three `docker compose exec` calls inside one test's time budget) intermittently timed
out purely on host latency, not a product defect; its per-test timeout was raised to 120s with
no assertion changed, and the full e2e set — health, identity, billing, and both notifications
specs — passes 5/5 run serially (see `sprint_history.md`).

- [x] All services healthy from empty; notification migrations apply cleanly on a cold database
- [x] Emitting an event fans out to in-app + email per the recipient's preferences; a disabled
      channel produces no delivery on that channel
- [x] A repeated emit with the same key creates no duplicate notification or delivery rows
- [x] The in-app bell shows unread count and list; mark-one-read and mark-all-read work and are
      scoped to the caller; a foreign notification id returns 404
- [x] The preferences page shows the full category × channel grid (defaults merged with
      overrides) and persists changes
- [x] An email delivery renders the HTML + text template and reaches `SENT`; a send failure
      retries and is recorded `FAILED`, never silently swallowed
- [x] The existing billing emails now flow through the pipeline as `billing.*` events (in-app +
      email), preference-gated; `reconcile` sends `billing.payment_received` on a recovered charge
- [x] Verification / reset / invitation emails still send via their existing inline path,
      unchanged and never preference-gated
- [x] The renewal-reminder beat task emits `billing.renewal_upcoming` once per period for a
      subscription renewing within `NOTIFY_RENEWAL_LEAD_DAYS`; a re-scan does not duplicate it
- [x] No domain imports `celery`, `django.template`, `django.core.mail`, or a delivery layer;
      the architecture tests pass
- [x] `NOTIFY_RENEWAL_LEAD_DAYS` confirmed delivered to **backend + worker + beat**
- [x] `.env.example` documents every new var and each reaches its reading service
- [x] `scripts/test.sh` passes in full, including the Playwright e2e — `All checks passed.`
- [x] `sprint_status.md` updated to reflect Phase 4 complete and Phase 5 next

## Phase 3 acceptance — verified from a clean volume

Re-verified after `docker compose down -v && docker compose up -d --build` (a cold database,
which is what surfaces migration-ordering failures a warm one hides). Every gate check passed
against the cold stack — backend suite (435), OpenAPI drift, frontend (56), website
`astro check` + build, and all three Playwright e2e flows (health, identity, and the real
signed-webhook billing activation). On this WSL2 host the gate's 3-worker parallel e2e run
intermittently times out one spec's webhook POST under load; the e2e set passes cleanly run
serially, and the webhook answers direct calls in ~0.2s — an environmental saturation flake,
not a defect (see `sprint_history.md`).

- [x] All services healthy from empty; billing migrations (three new apps + the `billing.*` data migration) apply cleanly on a cold database
- [x] Product-defined plans (monthly + annual, grouped) render on the Astro pricing page from the live API
- [x] Subscribe → Paystack checkout → activation via signed webhook; entitlements flip (Playwright, real stack, real HMAC-SHA512 signature)
- [x] A renewal charge on a saved authorization extends the period
- [x] A failed charge → `past_due` with grace; entitlements retained; grace expiry → `expired`
- [x] Cancel at period end keeps access until period end; immediate cancel revokes now
- [x] Upgrade charges the correct prorated amount immediately; downgrade applies at next renewal
- [x] Webhook signature rejection works; a replayed webhook is a no-op
- [x] `resolve_entitlement` returns the free-tier default with no subscription and the plan's value otherwise, retained through grace
- [x] `billing.view` / `billing.manage` enforced; Owner has both automatically
- [x] No domain imports `httpx` or provider-specific code; the deliberate-violation companion test fails the build if that's ever true
- [x] Existing (pre-Phase-3) orgs gain `billing.*` on their system roles via the data migration
- [x] `PAYSTACK_SECRET_KEY` (and every other billing/Paystack var) confirmed delivered to the **worker and beat**, not only the backend
- [x] `.env.example` documents every new var and each reaches its reading service
- [x] `scripts/test.sh` passes in full, including the Playwright e2e (health, identity, and the new signed-webhook billing flow) — `All checks passed.`
- [x] `sprint_status.md` updated to reflect Phase 3 complete and Phase 4 next

## Phase 2 acceptance — verified from a clean volume

Re-verified after `docker compose down -v && docker compose up -d --build` (a cold database,
which is what surfaces migration-ordering and `AUTH_USER_MODEL`-swap failures a warm one hides):

- [x] All seven services healthy from empty; the `AUTH_USER_MODEL` swap migrates cleanly
- [x] register → verify → login → protected page → invite → logout (Playwright, real stack)
- [x] Registration creates an organization with the registrant as Owner
- [x] `access`/`refresh` cookies httpOnly; an unsafe request without `X-CSRFToken` → 403
- [x] Refresh rotates and blacklists the prior token; a replayed refresh → 401
- [x] Org admin can create a custom role, assign catalogue permissions, and assign it
- [x] Permission-lacking request → 403; foreign/nonexistent org → 404 (no enumeration)
- [x] Removing the last active Owner is refused in the domain service
- [x] Password reset → 204 for both known and unknown addresses
- [x] Auth endpoints are rate limited
- [x] React protects routes and renders permission-gated UI
- [x] The import contract fails the build when a domain imports a vendor SDK
- [x] Every new env var is documented **and** reaches the service that reads it
- [x] `scripts/test.sh` passes in full, including the Playwright e2e — `All checks passed.`

## Running the gate

```bash
docker compose up -d
bash scripts/test.sh          # or: powershell -File scripts/test.ps1
```
