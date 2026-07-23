# Sprint Status

Direction and current priority. Completed-sprint detail lives in `sprint_history.md`;
per-task detail lives in the git log.

## Roadmap

| Phase | Scope | Status |
|---|---|---|
| 1 — Foundation | Seven-service Docker skeleton; layered Django; React; Astro; test harness | ✅ Complete |
| 2 — Identity & Access | Auth, organizations, RBAC, backend-enforced authorization, auth UI | ✅ Complete |
| **3 — Billing** | **Plans, subscriptions, entitlements, payment records, Paystack, webhooks** | **⬅ Next** |
| 4 — Communications | In-app notifications, email, preferences, background delivery | Upcoming |
| 5 — Production readiness | Health, logging, security review, deploy docs, perf, validation | Upcoming |

## Current priority

Begin Phase 3 — Billing. Brainstorm and write the spec, then the plan, before implementing.

Two things to carry into Phase 3's planning, learned in Phase 2:

- **Generate frontend types from the backend OpenAPI schema** (drf-spectacular, already
  wired), rather than hand-writing them in the plan. Phase 2 hand-wrote frontend contracts
  that drifted from the backend and were corrected seven times in review.
- **Reuse the established patterns as defaults**, so they are not re-violated: row-locking
  for any read-modify-write invariant (`transaction.atomic` + `select_for_update`);
  CSRF-protected view base classes for cookie-authed unsafe endpoints; the permission
  predicate resolved only in `domains/access`; the provider-boundary rule (Paystack behind
  an interface in `integrations/`, never imported by a domain — the import contract now
  enforces this).

## Blockers

None.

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
