# Sprint Status

Direction and current priority. Completed-sprint detail lives in `sprint_history.md`;
per-task detail lives in the git log.

## Roadmap

| Phase | Scope | Status |
|---|---|---|
| 1 — Foundation | Seven-service Docker skeleton; layered Django; React; Astro; test harness | ✅ Complete |
| 2 — Identity & Access | Auth, organizations, RBAC, backend-enforced authorization, auth UI | ✅ Complete |
| **3 — Billing** | **Plans, subscriptions, entitlements, payment records, Paystack, webhooks** | **✅ Complete** |
| **4 — Communications** | **In-app notifications, email, preferences, background delivery** | **⬅ Next** |
| 5 — Production readiness | Health, logging, security review, deploy docs, perf, validation | Upcoming |

## Current priority

Begin Phase 4 — Communications. Brainstorm and write the spec, then the plan, before
implementing.

Things to carry into Phase 4's planning, learned in Phase 3:

- **State-machine transitions need their own idempotency guard, distinct from the
  payment-record guard.** `record_payment`/`finalize_payment` being idempotent did not
  automatically make `verify` or the webhook idempotent against *subscription* activation —
  each mutation path (checkout, verify, webhook, renew, reconcile) needed its own
  already-terminal / already-INCOMPLETE check before calling the domain service.
- **A background reconcile/sweep task is not exempt from the "does it actually change state"
  test.** `reconcile` initially only flipped stale PENDING payments to FAILED without ever
  activating a subscription whose webhook simply never arrived — write a test that asserts
  the END state (subscription ACTIVE), not just that the task ran without error.
- **Any field influenced by external, attacker-reachable input (webhook metadata, in
  particular) must be treated as untrusted at the point it is dereferenced**, not just
  validated at the API boundary — `metadata.subscription_id` needed a non-raising resolver
  because a malformed/garbage id must not crash the webhook (and silently drop the delivery
  by taking down request handling before the WebhookEvent row is recorded).
- **The env-delivery guard must extend to every process that reads the variable, not just the
  web process** — Phase 2 only checked `backend`; Phase 3's renewal/reconcile logic runs in
  `celery-worker`/`celery-beat`, and `scripts/test.sh`/`test.ps1` now check both.

## Blockers

None.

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
