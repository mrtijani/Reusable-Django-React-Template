# Phase 3 — Billing

**Status:** Approved, ready for implementation planning
**Date:** 2026-07-23
**Source PRD:** [docs/reusable-project-template.md](../../reusable-project-template.md) §4.4, §4.5, §4.8, §10 Phase 3
**Predecessor:** [Phase 2 — Identity and Access](2026-07-22-phase-2-identity-and-access-design.md)

## Scope

Phase 2 delivered identity: users, organizations, memberships, roles, and backend-enforced
authorization. Phase 3 delivers the billing layer that every commercial product built from
this template needs: product-defined plans, a subscription lifecycle the template owns
end to end, entitlements that product code checks, payment and invoice records, Paystack
behind a swappable provider boundary, and webhook processing.

Billing attaches to the **organization** (decided in Phase 2). One organization has at most
one non-terminal subscription at a time.

**In scope:** product-defined plans (monthly/annual), a code-declared entitlement catalogue
with per-plan values and a resolution service, the subscription state machine (trials,
activation, renewal, failed-payment grace, expiry, cancellation, plan changes with
proration), saved-authorization recurring charges owned by our own scheduler, payment and
invoice records, the `PaymentGateway` provider boundary with a Paystack adapter, signature-
verified idempotent webhook processing, `billing.*` permissions, Celery beat tasks for
renewal / trial-end / expiry / reconciliation, transactional billing emails through the
existing `EmailSender` boundary, the React billing surface, and the Astro pricing page.

**Explicitly out of scope:** in-app notifications, notification preferences, and scheduled
renewal *reminders* (Phase 4 — Communications); refund *initiation* (only refund status
reflected from the provider is recorded); multi-currency within one deployment (a single
`BILLING_CURRENCY` per install); dunning beyond a single fixed grace window; tax/VAT
computation; proration *refunds* on downgrade (downgrades apply at next renewal, so no
mid-cycle credit is owed); usage-based / metered billing; and a cross-org staff billing
console beyond Django admin.

Refund initiation and metered billing are excluded deliberately, not by omission. PRD §4.5
asks for "refund status where applicable" — we record the status Paystack reports; we do not
build a refund-issuing workflow. A product that needs one adds it behind the same
`PaymentGateway` boundary.

## Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Recurring engine | **We own it** — charge saved authorizations from our own scheduler | Most provider-agnostic; Paystack Plans/Subscriptions unused, so swapping to another provider touches only `integrations/`. Respects the provider-boundary invariant. Costs us the renewal/retry/expiry task logic. |
| Entitlements | Code-declared catalogue + per-plan values | Mirrors the Phase 2 permission catalogue. Typed and validated; a product extends by adding a catalogue entry, not a schema change. |
| Entitlement default | Catalogue default = the "free tier" floor | `resolve_entitlement` always returns a definitive value even with no subscription, so product code never special-cases "not subscribed." |
| Domain decomposition | Two domains: `billing` + `payments` | Subscription *state* and *money movement* are separable, independently testable seams. One combined domain would grow to do several unrelated things — the split AGENTS.md prescribes. |
| Cross-domain orchestration | Composed at the delivery edge | Domain services stay single-domain and fake-testable; `api/` and `tasks/` compose `billing` + `payments` + gateway. Neither domain imports the other or the SDK. |
| Money representation | Integer minor units (kobo/cents), server-computed | No floats; amounts derive from the `Plan`, never from the client. |
| Plan shape | `Plan` = sellable unit (tier + interval + price); `group` slug pairs variants | Monthly/annual are separate `Plan` rows sharing a `group`; explicit and easy for a product to refactor. |
| Plan change | Upgrade immediate + prorated; downgrade at next renewal | Standard SaaS rule; sidesteps mid-cycle refund math. Proration is the riskiest unit and gets dedicated tests. |
| Grace | Single fixed window (`BILLING_GRACE_DAYS`); entitlements retained during grace | Grace exists to preserve access through a transient payment failure. Multi-step dunning is a product concern. |
| Payment confirmation | Webhook (source of truth) + verify-on-callback fallback, both idempotent | Never trust a client redirect param. Redundant paths close the webhook-delay gap; idempotency makes double-confirmation safe. |
| Billing messages in Phase 3 | Transactional emails only, via existing `EmailSender` | Makes the slice real end to end. Scheduled reminders + in-app notifications + preferences are Phase 4. |
| Admin management | Org-admin via `billing.manage`; cross-org staff via Django admin | Keeps the template simple; a product adds a staff console if it needs one. |

## Amendments (2026-07-23, during planning)

Writing the implementation plan surfaced two points where the approved design was wrong or
underspecified. Both are resolved here; the sections above already reflect them.

1. **`billing.*` permissions need a data migration for existing orgs.** The design claimed
   Owner would gain them "with no data migration." That is false:
   `domains/access/services.py::resolve_permissions` reads stored `RolePermission` rows, and
   `domains/organizations/services.py` seeds those rows from `catalogue.ALL` (Owner),
   `catalogue.ALL - {ORG_DELETE}` (Admin), and `catalogue.VIEW_PERMISSIONS` (Member) **at org
   creation time**. Adding a catalogue entry only affects orgs created afterward. Resolved by
   a data migration in `domains/organizations/migrations/` that adds `billing.view` +
   `billing.manage` to existing Owner and Admin system roles and `billing.view` to existing
   Member system roles, idempotently.

2. **The provider boundary forbids the HTTP client, not a "paystack" SDK.** The Paystack
   adapter is hand-rolled against Paystack's REST API using `httpx` (added as a backend
   dependency via the two-step `uv lock` process in AGENTS.md); there is no `paystack` pip
   package to forbid. The enforced boundary is therefore: `httpx` is added to the domains'
   forbidden-import list (the `test_architecture.py` AST scan and the import-linter
   `forbidden_modules` contract), and the deliberate-violation companion test plants an
   `import httpx` in a domain to prove the check bites. This keeps all network and
   provider-specific code confined to `integrations/paystack/`.

## Architecture

### Domains and data model

**`domains/billing/`** — catalogue and lifecycle:

- `Plan` — `group` (slug pairing monthly/annual variants), `interval` (`monthly`|`annual`),
  `amount` (integer minor units), `currency`, `trial_days` (0 = none), `is_active`,
  `is_public`, display fields, ordering.
- `PlanEntitlement` — `(plan, key, value)`; `key` validated against the entitlement
  catalogue, `value` typed by the catalogue entry (numeric limit / boolean / `"unlimited"`).
- `Subscription` — FK `organization`, FK `plan`, `status`, `current_period_start`,
  `current_period_end`, `trial_end` (nullable), `cancel_at_period_end` (bool),
  `canceled_at` (nullable), `grace_until` (nullable), `pending_plan` (nullable FK, for a
  scheduled downgrade). **Partial unique constraint:** at most one subscription per org in a
  non-terminal status.

**`domains/payments/`** — money movement:

- `PaymentMethod` — saved provider `authorization_code` + `customer_code`, `last4`,
  `card_type`, `exp_month/year`, `is_default`, FK `organization`. What recurring charges reuse.
- `Payment` — `amount`, `currency`, `status` (`pending`|`success`|`failed`|`refunded`),
  `purpose` (`initial`|`renewal`|`plan_change`), `provider`, `provider_reference`
  (**unique** → idempotency), `failure_reason`, nullable FK `subscription`, timestamps
  (`created_at`, `paid_at`).
- `Invoice` — receipt record: `number`, `amount`, `currency`, `period_start`, `period_end`,
  line items, FK `Payment`, `issued_at`. Record + API only; **not** emailed in Phase 3.
- `WebhookEvent` — raw provider event stored for idempotency and audit; dedup on the
  provider event id.

FKs to the user/org follow the Phase 2 rule (`settings.AUTH_USER_MODEL`; org via the
concrete `Organization` model as Phase 2 domains do).

### The entitlement catalogue

A code-declared catalogue (a leaf module in `domains/billing/`, importing nothing from other
domains — the Phase 2 catalogue shape) enumerates entitlement keys, each with a type
(numeric limit / boolean / unlimited) and a **default** value (the free-tier floor).
`PlanEntitlement.key` is validated against it, exactly as `RolePermission.permission` is
validated against the permission catalogue.

`resolve_entitlement(organization, key)`:
- If the org has a subscription with status in `{trialing, active, past_due}`, return the
  current plan's value for `key`.
- Otherwise return the catalogue default.

So grace (`past_due`) retains access, and "no subscription" yields the free-tier value rather
than an error. This service is the reusable seam product code calls; product code never reads
`Subscription` directly to make an access decision.

### The subscription state machine

States: `incomplete`, `trialing`, `active`, `past_due`, `expired`, `canceled`. The machine
is pure `domains/billing/` code that receives a charge **outcome**, never the gateway.

- **Checkout created** → `incomplete` (or `trialing` if `trial_days > 0`, with no upfront charge).
- **First charge succeeds** → `active`; set the period from the plan interval.
- **Trial ends** (beat) → charge the saved authorization → `active` on success; `past_due`
  with `grace_until = now + BILLING_GRACE_DAYS` on failure.
- **Renewal due** (beat, `current_period_end ≤ now`, status `active`) → charge → extend
  period and stay `active` on success; `past_due` + set `grace_until` on failure.
- **Retry during grace** (beat) → `active` on success; **grace expires** → `expired`.
- **Cancel** → default `cancel_at_period_end = true` (stays `active` until period end, then
  `expired`); an immediate-cancel option → `canceled` now, entitlements revoked immediately.
- **Plan change** → **upgrade:** immediate, prorated charge for the remainder of the cycle,
  plan switched now. **Downgrade:** `pending_plan` set, applied at next renewal (no mid-cycle
  refund). Proration = remaining-fraction-of-period × (new − old) amount, computed in integer
  minor units with a documented rounding rule; it is the single riskiest unit and gets
  dedicated tests including boundary cases (same-day change, near-zero remainder).

### The provider boundary

`domains/payments/` defines a `PaymentGateway` protocol; `integrations/paystack/` implements
it — the exact shape of the Phase 2 `EmailSender` boundary. Methods:

- `initialize_transaction(amount, email, reference, metadata)` → `authorization_url`.
- `verify_transaction(reference)` → status, amount, authorization details.
- `charge_authorization(authorization_code, amount, email, reference)` → charge result.
- `verify_webhook_signature(raw_body, signature)` → bool.

No domain imports `paystack` or `requests`. The import-contract deliberate-violation test
gains a companion asserting `import paystack` inside a domain fails the build; adding a
provider means adding its top-level package to the forbidden contract in the same commit.

### Flows

**Subscribe:**
1. `POST /subscription/checkout/` → `billing` creates an `incomplete` subscription;
   `payments` initializes a transaction for the **server-computed** plan amount → returns the
   Paystack `authorization_url`.
2. Frontend redirects to Paystack; the user pays; Paystack redirects back to a callback route.
3. Confirmation arrives by **two idempotent paths**, whichever lands first: the **webhook**
   (source of truth) and a **verify** call on the returned reference (fallback for webhook
   delay). The first success saves the `PaymentMethod`, records the `Payment`, and activates
   the subscription. The second is a no-op.

**Webhook** — `POST /api/v1/billing/webhook/paystack/`, `AllowAny`, but every request is
HMAC-SHA512-verified against `PAYSTACK_SECRET_KEY` over the **raw** request body (read before
DRF parsing). Idempotent via `WebhookEvent` dedup on the Paystack event id; replays are
no-ops. Handles `charge.success` and charge-failure events; unknown types are stored and
ignored. Its auth *is* the signature — an explicit Phase 5 security-review item, like the
health endpoint.

### Background processing

Thin `tasks/` wrappers calling domain services; failures recorded and observable (the
architectural invariant); all idempotent:

- `renew_due_subscriptions` — period ended → charge saved authorization.
- `end_trials` — trial ended → convert to paid.
- `expire_past_due_subscriptions` — grace expired → expire.
- `reconcile_pending_payments` — `pending` payments older than N minutes → re-verify against
  Paystack (closes the gap when both webhook and callback are missed).

### Transactional email

Through the existing `EmailSender` boundary, for events Phase 3 directly causes: payment
succeeded, payment failed / entered grace, subscription canceled/expired. Scheduled renewal
reminders and in-app notifications/preferences are Phase 4.

### Authorization and access catalogue

`billing.view` and `billing.manage` are added to the `domains/access` catalogue. Newly
created orgs seed them automatically (system roles are seeded from the catalogue at org
creation: Owner and Admin get both, Member gets `billing.view` via the derived
`VIEW_PERMISSIONS` set). **Existing orgs require a data migration** — see Amendment 1: Phase 2
resolves permissions from stored `RolePermission` rows, not live from the catalogue, so the
new strings must be written onto existing system roles. A foreign/nonexistent subscription
returns 404, not 403 (the Phase 2 no-enumeration rule).

## API surface

Under `api/v1/billing/`, using the Phase 2 shared foundation (error envelope, pagination,
CSRF-protected base classes for cookie-authed unsafe requests, `HasOrgPermission`). Frontend
types are **generated from the OpenAPI schema** via drf-spectacular, not hand-written (the
Phase 2 lesson).

- `GET /plans/` — active public plans; `AllowAny` (Astro pricing + in-app both read it).
- `GET /subscription/` — current subscription + entitlement snapshot; `billing.view`.
- `POST /subscription/checkout/` → `authorization_url`; `billing.manage`.
- `GET /subscription/verify/?reference=` — callback verification fallback; `billing.manage`.
- `POST /subscription/change/` — upgrade/downgrade; `billing.manage`.
- `POST /subscription/cancel/` — `at_period_end` flag; `billing.manage`.
- `GET /payments/` — paginated history; `billing.view`.
- `GET /invoices/`, `GET /invoices/{id}/` — invoice records; `billing.view`.
- `POST /webhook/paystack/` — signature-verified; `AllowAny`.

Org-admin management (view/cancel/adjust) is covered by `billing.manage`. Cross-org staff
management is left to Django admin.

## Frontend and website

**React** — a Billing page: current plan/status/renewal date, saved card (`last4`), a plan
grid with subscribe/upgrade/downgrade/cancel, payment history, and an invoice list (printable
record). Checkout redirects to the Paystack `authorization_url` and returns to a callback
route that calls verify. Entitlement-gated UI is UX only; the backend is the control. Coherent
unstyled placeholders a product restyles — not a design system.

**Astro** — a public Pricing page rendering `GET /plans/`, grouped by `group` slug with a
monthly/annual toggle and a CTA into registration/checkout.

## Configuration

New env vars, documented in `.env.example` and confirmed to reach the services that read them
(`docker compose exec … printenv`, per AGENTS.md — documenting is not delivering):

- `PAYSTACK_SECRET_KEY`, `PAYSTACK_PUBLIC_KEY` — **must reach the worker/beat**, not only the
  backend, because renewal/charge tasks run there. The env-delivery guard (currently
  backend-only, a Phase 2 deferred item) is extended to the worker as part of this phase.
- `BILLING_CURRENCY` (single currency per install), `BILLING_GRACE_DAYS`.
- The Paystack webhook path and callback/return URL as needed.

`config/settings/prod.py` continues to fail loudly on missing secrets.

## Testing

Business logic tested through `domains/` with fakes (AGENTS.md), plus the real-stack e2e:

- `FakePaymentGateway` — no network in unit tests.
- State-machine transitions across every edge above; entitlement resolution including the
  free-tier default and grace retention.
- **Proration math** — dedicated tests including same-day change and near-zero remainder.
- Webhook — valid signature accepted, invalid rejected, replay is a no-op.
- Architecture — the import-contract companion asserting `import httpx` in a domain fails
  (Amendment 2: the boundary forbids the HTTP client, since the adapter is hand-rolled).
- **e2e (Playwright, real stack, no external network):** drive checkout to the redirect, then
  POST a correctly-**signed** webhook payload to the running stack and assert the subscription
  activates and entitlements flip — the whole slice end to end without depending on Paystack's
  servers. Re-verified from a cold volume (`down -v` then `up --build`), the Phase 1/2
  discipline that surfaces migration-ordering and env-delivery defects a warm database hides.

## Acceptance criteria

Verified from a clean volume:

- [ ] All services healthy from empty; billing migrations apply cleanly on a cold database.
- [ ] Product-defined plans (monthly + annual, grouped) render on the Astro pricing page from
      `GET /plans/`.
- [ ] Subscribe → Paystack checkout → activation via signed webhook; entitlements flip.
- [ ] A renewal charge on a saved authorization extends the period.
- [ ] A failed charge → `past_due` with grace; entitlements retained; grace expiry → `expired`
      with entitlements dropped to the free-tier default.
- [ ] Cancel at period end keeps access until period end; immediate cancel revokes now.
- [ ] Upgrade charges the correct prorated amount immediately; downgrade applies at next renewal.
- [ ] Webhook signature rejection works; a replayed webhook is a no-op.
- [ ] `resolve_entitlement` returns the free-tier default with no subscription and the plan
      value while subscribed/trialing/in-grace.
- [ ] `billing.view` / `billing.manage` enforced; Owner has both automatically; a
      foreign/nonexistent subscription returns 404.
- [ ] No domain imports `httpx` or provider-specific code; the deliberate-violation companion
      test fails as designed.
- [ ] Existing (pre-Phase-3) orgs gain `billing.*` on their system roles via the data migration.
- [ ] `PAYSTACK_SECRET_KEY` confirmed delivered to the **worker**, not only the backend.
- [ ] `.env.example` documents every new var and each reaches its reading service.
- [ ] `scripts/test.sh` passes in full, including the Playwright e2e — `All checks passed.`
- [ ] `sprint_status.md` updated to reflect Phase 3 complete and Phase 4 next.
