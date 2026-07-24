# Phase 4 — Communications

**Status:** Approved, ready for implementation planning
**Date:** 2026-07-24
**Source PRD:** [docs/reusable-project-template.md](../../reusable-project-template.md) §4.6, §4.7, §4.8, §10 Phase 4
**Predecessor:** [Phase 3 — Billing](2026-07-23-phase-3-billing-design.md)

## Scope

Phases 1–3 delivered the foundation, identity, and billing. Phase 4 delivers the reusable
**communications** layer every product built from this template needs: a single event-driven
notification system that fans one semantic event out to multiple channels (in-app and email),
gated by per-user preferences, delivered in the background, and tracked per delivery.

The event pipeline is the reusable core. A product emits `billing.payment_failed` once; the
template decides who is notified, on which channels, renders the copy, delivers it off the
request path, and records whether each delivery succeeded. Adding a new channel (SMS, push)
later means adding a delivery path, not rewriting emitters.

**In scope:**

- A new `domains/notifications/` domain: an in-app `Notification` inbox with read/unread
  state, a category × channel `NotificationPreference` matrix with code-shipped defaults, and
  a `NotificationDelivery` record that makes outbound (email) delivery observable and
  idempotent — the seam for future channels.
- An `emit` service that resolves recipients × channels × preferences and writes the rows
  transactionally and idempotently, handing outbound deliveries to an **injected
  `DeliveryQueue` port** (the codebase's established injection pattern) so the domain never
  imports Celery.
- A code-declared **event catalogue** (pure Python, no templates) mapping each `event_type`
  to its category and per-channel default-enabled state.
- HTML + plain-text **email templates per event**, rendered in the delivery layer from the
  delivery's stored context; the `EmailSender` port extended with an optional `html` body.
- A `tasks/notifications.deliver_notification` Celery task that renders, sends, and marks the
  delivery SENT/FAILED with the same retry posture as the existing `send_email` task.
- A `POST`/`GET` **API** under `api/v1/notifications/`, scoped to `request.user`: list,
  unread count, mark-read, mark-all-read, and get/put the preferences matrix.
- **Frontend:** a notification bell (unread badge, dropdown, mark-read; interval polling) and
  a preferences page; types regenerated from the OpenAPI schema.
- **Retrofit** the existing ad-hoc billing emails in `tasks/billing.py` (and the
  billing webhook/views) onto the pipeline, emitting `billing.*` events; this also closes the
  Phase 3 gap where `reconcile` sent no email on a recovered charge.
- **Scheduled renewal reminders:** a beat task that scans subscriptions renewing within
  `NOTIFY_RENEWAL_LEAD_DAYS` and emits `billing.renewal_upcoming`, idempotent per period.

**Explicitly out of scope:**

- **The security/transactional emails stay on their current inline path.** Verification,
  password reset, and invitation emails continue to call `EmailSender.send()` with inline
  bodies in their domain services. They are security-critical, already working, and never
  preference-gated; Phase 4 deliberately does not route them through the new pipeline. Two
  email paths coexist as an accepted trade-off — see Decisions.
- **Real-time transport (WebSockets/SSE).** The bell polls on an interval. Push transport is a
  product concern a downstream project can add.
- **Additional channels (SMS, push, Slack).** The `channel` enum and `NotificationDelivery`
  shape are designed to extend, but only in-app and email ship in Phase 4.
- **Per-event preference granularity.** Preferences are category × channel, not per-event.
- **Notification digests / batching / quiet hours.** Each event delivers immediately.
- **Cross-user or org-broadcast admin messaging UI** beyond a DEBUG-only demo emit command and
  Django admin.
- **In-app localization / per-event frontend renderers.** In-app copy is emitter-supplied and
  stored as text (see Decisions), so no client-side per-event rendering is built.

## Decisions

| Decision | Choice | Rationale |
|---|---|---|
| System shape | **Unified event → channel fan-out** | One pipeline emits a semantic event and fans out to channels gated by preferences. Matches PRD §4.6 "event-based creation" and "future channels"; avoids two parallel systems. |
| Dispatch mechanism | **Direct domain `emit` service + injected `DeliveryQueue` port** | Recipient/preference decisions are business rules → stay in `domains/`, fake-testable. The delivery layer injects a `CeleryDeliveryQueue` that resolves the task by name (mirrors `QueuedEmailSender`), so the domain never imports `celery`. Rejected: Django signals (implicit, layering smell, hard to fake) and Celery-only (pushes business decisions into `tasks/`). |
| Preference granularity | **Category × channel matrix**, code-shipped defaults | Balances control and simplicity; scales as products add events without a new preference row per event. A missing row falls back to the catalogue default. |
| Recipient resolution | **Emitter passes explicit recipients** | The emitter already has org context (billing resolves owners via `Membership`). Keeps the notifications core from importing every other domain's models — no reverse coupling. |
| Notification scoping | **Per-user, with an optional `organization` context FK** | A user can belong to many orgs; the bell shows all of a user's notifications with the org as a label. Account-level events (no org) and org-level events share one model with no special case. |
| Email content | **HTML + plain-text Django templates per event**, rendered in the delivery layer | Product-ready branded email out of the box. Rendering must live in `tasks/`/`integrations/` because `domains/**` may not import `django.template` (enforced). |
| In-app copy | **Emitter supplies `title`/`body`; stored on the row** | Simplest model and API; the frontend renders stored strings with no per-event logic. Minor copy duplication with the email template is accepted; each event's two surfaces stay independently simple. |
| Security emails | **Left on their current inline path** | Least churn on working, security-critical code. They are never preference-gated and gain nothing essential from the pipeline in Phase 4. |
| Renewal reminders | **Scheduled beat task emitting `billing.renewal_upcoming`** | Demonstrates the scheduled → event pattern end to end and completes the PRD §4.7 email list; a deterministic per-period `dedup_key` stops a daily scan re-notifying. |
| In-app delivery tracking | **The `Notification` row itself is the record**; `NotificationDelivery` covers only outbound async channels | Avoids a redundant `channel=IN_APP` delivery row. A deliberate asymmetry, called out so it is not mistaken for an oversight. |
| Idempotency | **Emitter-supplied stable key → unique `dedup_key`** on both `Notification` and `NotificationDelivery` | Carries forward the Phase 3 lesson: at-least-once delivery must not duplicate. A retried/redelivered emit is a no-op. |
| Authorization | **`request.user`-scoped; no new org permission** | A user reads and manages *their own* notifications and preferences. No `HasOrgPermission` needed; being authenticated suffices, filtered to the caller. |

## Amendments (2026-07-24, during planning)

Writing the implementation plan surfaced two points where the approved design was
underspecified. Both are resolved here; the sections below already reflect them.

1. **Channel defaults belong to the *category*, not the event.** The design described the
   catalogue as mapping each `event_type` to "its category and its per-channel
   default-enabled map." That does not compose with a **category × channel** preference
   matrix: `channel_enabled(recipient, category, channel)` is asked for a category, so an
   event-level default gives it nothing to fall back to when the user has no stored row.
   Resolved by declaring per-channel defaults on the **category** (`CategorySpec.defaults`)
   and having the event map declare only `event_type → category`. Every event attempts every
   channel, gated by its category's preference. This is also why `system.announcement` can
   default to in-app-only while billing defaults to both.

2. **The outbound enqueue must happen after the transaction commits.** `emit` writes the
   `Notification` / `NotificationDelivery` rows inside `transaction.atomic`. Enqueuing the
   Celery delivery inside that block races the worker: it can pick the task up and query for
   a row the committing transaction has not yet made visible, producing a spurious "delivery
   not found." Resolved by registering the enqueue via `django.db.transaction.on_commit`
   (`django.db` is explicitly permitted in domains). Tests drive it with pytest-django's
   `django_capture_on_commit_callbacks(execute=True)`.

## Architecture

### Domain and data model — `domains/notifications/`

FKs to the user follow the Phase 2 rule (`settings.AUTH_USER_MODEL`); the org context FK uses
the concrete `Organization` model, as Phase 2/3 domains do.

**`Notification`** — the in-app inbox item, created **only** when the in-app channel is enabled
for the recipient + category:

- `recipient` (FK `AUTH_USER_MODEL`), `organization` (FK, `null=True` — context, not required).
- `category` (validated against the catalogue), `event_type` (e.g. `billing.payment_failed`).
- `title`, `body` — emitter-supplied display text, stored and rendered as-is.
- `data` (JSONField, `default=dict`) — structured payload for a deep link / CTA.
- `read_at` (DateTimeField, `null=True`) — read/unread state.
- `dedup_key` (unique) — `f"{event_type}:{recipient_id}:{key}"`.
- `created_at`. Indexed `(recipient, -created_at)` and `(recipient, read_at)`; default
  ordering `-created_at`.

**`NotificationPreference`** — the category × channel matrix:

- `recipient` (FK), `category`, `channel`, `enabled` (bool).
- `unique_together = (recipient, category, channel)`.
- A missing row means "use the catalogue default" — rows are written only when a user
  overrides a default, so a new user needs no backfill.

**`NotificationDelivery`** — outbound-channel delivery tracking (the future-channels seam):

- `recipient` (FK), `organization` (FK, `null=True`), `event_type`, `category`.
- `channel` — `EMAIL` in Phase 4; the enum is where `SMS`/`PUSH` land later.
- `status` — `PENDING` | `SENT` | `FAILED`.
- `attempts` (int), `error` (text), `context` (JSONField) — the payload the template renders
  from, so the delivery is self-contained and re-renderable on retry.
- `dedup_key` (**unique**) — `f"{event_type}:{recipient_id}:{channel}:{key}"`.
- `created_at`, `sent_at` (nullable).

### The event catalogue

`domains/notifications/catalogue.py` — a pure-Python leaf module importing nothing from other
domains and **no templates** (the Phase 2 permission-catalogue / Phase 3 entitlement-catalogue
shape). It enumerates:

- **Channels:** `in_app`, `email` — the strings both the preference matrix and the delivery
  rows use.
- **Categories:** `BILLING`, `MEMBERSHIP`, `SYSTEM` (extensible by a product), each carrying a
  human label and its **per-channel default-enabled map** — e.g. `BILLING → {in_app: true,
  email: true}`, `SYSTEM → {in_app: true, email: false}`. Defaults sit here, at the same
  granularity as the preference matrix (see Amendment 1).
- **Events:** each `event_type` → its category, e.g. `billing.payment_failed → BILLING`. An
  event attempts every channel; its category's preference decides which actually fire.

`Notification.category` and preference lookups validate against it, exactly as
`RolePermission.permission` validates against the permission catalogue. Adding a product event
is a catalogue entry plus (for email) a template — not a schema change.

Phase 4 seeds these events: `billing.payment_received`, `billing.payment_failed`,
`billing.renewal_upcoming`, `billing.subscription_canceled`, `billing.subscription_expired`,
and one `system.announcement` demo event exercised by the demo command and e2e.

### Services — `domains/notifications/services.py`

- `channel_enabled(recipient, category, channel) -> bool` — reads the preference row, falls
  back to the catalogue default. The single place preference policy lives.
- `emit(*, event_type, recipients, title, body, data, organization, key, queue) -> None` —
  the fan-out, in one `transaction.atomic`:
  1. Resolve `category` from the catalogue for `event_type`.
  2. For each recipient, for each channel the catalogue declares:
     - Skip if `channel_enabled` is false.
     - **In-app:** `get_or_create` a `Notification` on its `dedup_key` (idempotent).
     - **Outbound (email):** `get_or_create` a `PENDING` `NotificationDelivery` on its
       `dedup_key`; collect the id if newly created.
  3. Register the collected enqueues via `transaction.on_commit`, so the worker never queries
     for a row the committing transaction has not yet made visible (Amendment 2).
  4. The `dedup_key`s make a repeated emit (task retry, redelivery, overlapping beat) a no-op
     at both the DB constraint and the `get_or_create` guard — the Phase 3 discipline.

The email **subject reuses the emitter-supplied `title`**, so a single string serves the
in-app title and the email subject; only the email *body* is templated. This is what keeps the
accepted in-app/email copy duplication down to the body alone.

`emit` writes models and calls the injected queue port; it imports no `celery`, no `tasks`, no
`integrations`, no `django.template`.

### Ports — `domains/notifications/ports.py`

- `DeliveryQueue` (Protocol): `enqueue(self, *, delivery_id: int) -> None`. The domain depends
  on this interface; the delivery layer supplies the concrete Celery-backed implementation,
  the same inversion `EmailSender` uses.

### The delivery layer

- **`integrations/notifications/queue.py` — `CeleryDeliveryQueue`** implements `DeliveryQueue`
  by resolving `tasks.notifications.deliver_notification` **by name** from Celery's registry
  and calling `.delay(delivery_id=…)` — a direct copy of `QueuedEmailSender`'s
  resolve-by-name / `.delay()` reasoning (avoids the forbidden `api → tasks` edge; honours
  `task_always_eager` under test settings). A test asserts the task name against the live
  registry, as `integrations/tests/test_email.py` does.
- **`tasks/notifications.py::deliver_notification(delivery_id)`** — thin, like every other
  task: load the `NotificationDelivery`; if already `SENT`, no-op (idempotent); otherwise
  render the email template pair for `event_type` from `delivery.context`, send via
  `get_email_sender()`, mark `SENT` + `sent_at`. On failure: increment `attempts`, log,
  re-raise for `autoretry_for` (same backoff/jitter/`max_retries` as `send_email_task`);
  mark `FAILED` when retries are exhausted. Failures are recorded and observable (the
  invariant).
- **Email templates** live at `backend/templates/notifications/email/<event>.{html,txt}`, with
  that directory added to the settings `TEMPLATES['DIRS']`, rendered via `render_to_string`. A
  base layout template (`notifications/email/base.html`) holds the shell a product restyles;
  per-event templates extend it. Every catalogue event with the email channel enabled must have
  both a `.html` and a `.txt` template; a missing template is a hard error at render time, not a
  silent empty body.

### Email boundary extension

`EmailSender.send` gains an optional `html: str | None = None`:

- `SmtpEmailSender` — uses `EmailMultiAlternatives` (plain-text body + attached HTML
  alternative) when `html` is provided, else the current `send_mail` path.
- `ConsoleEmailSender` — logs the presence of the HTML part.
- `QueuedEmailSender` / `tasks.email.send_email` — thread `html` through (a backward-compatible
  optional kwarg), so the existing security emails are unaffected and could adopt HTML later.

This is an additive change; the existing three-arg callers keep working.

### Retrofitting billing

`tasks/billing.py`'s inline `_notify_renewal_success` / `_notify_payment_failed` (which build
f-string bodies and call `QueuedEmailSender` directly) are replaced by a delivery-layer
`dispatch_event(...)` helper that resolves the org's recipient users and calls
`domains.notifications.services.emit`.

Recipient resolution adds a **new** `_org_owner_user(organization) -> User | None` helper
alongside the existing `_org_owner_email`; the latter is **not** changed to return a `User`,
because `gateway.charge_authorization(email=…)` still requires the address. Both share the same
owner-`Membership` lookup. Events emitted:

- Renewal/trial charge success → `billing.payment_received`.
- Charge failure / entered grace → `billing.payment_failed`.
- Cancellation and expiry (from the beat tasks and the cancel view) →
  `billing.subscription_canceled` / `billing.subscription_expired`.

`reconcile._reconcile_one` emits `billing.payment_received` on a recovered INITIAL charge,
closing the Phase 3 consistency gap (it previously activated + invoiced but sent no email).

### Scheduled renewal reminders

A new beat task **`tasks/notifications.py::send_renewal_reminders`** (kept with Phase 4's other
communications tasks rather than in `tasks/billing.py`, since it decides nothing about billing
state — it only reads it) scans `ACTIVE` subscriptions whose `current_period_end` falls within
`NOTIFY_RENEWAL_LEAD_DAYS` and are not `cancel_at_period_end`, and emits
`billing.renewal_upcoming` with
`key = f"{subscription.pk}:{int(period_end.timestamp())}"` so re-scans within the same period
dedup to a single reminder. Added to the beat schedule alongside the Phase 3 billing tasks.

### Architecture compliance

- `domains/notifications/**` imports none of `api`, `tasks`, `integrations`, `celery`,
  `rest_framework`, `django.http/shortcuts/views/urls/template`, `django.core.mail`, or
  `smtplib`. It reads/writes its own models and calls the injected `DeliveryQueue`.
- Template rendering (`django.template`) is confined to `tasks/`; the `EmailSender` HTML change
  is confined to `integrations/`.
- No new vendor SDK, so the import-linter `forbidden` contract and the AST scan are unchanged.
  The existing deliberate-violation companion tests still guard the boundary.

## API surface

Under `api/v1/notifications/`, using the Phase 2 shared foundation (error envelope,
pagination, CSRF-protected base classes for cookie-authed unsafe requests). All endpoints are
authenticated and **scoped to `request.user`** — a foreign notification id returns 404, not
403 (the no-enumeration rule). Frontend types are generated from the OpenAPI schema.

- `GET /notifications/` — the caller's notifications, paginated; `?unread=true` filter.
- `GET /notifications/unread-count/` — a dedicated badge-count endpoint (the bell polls this
  alone; it does not re-fetch the list to compute a count).
- `POST /notifications/{id}/read/` — mark one read (idempotent).
- `POST /notifications/read-all/` — mark all the caller's notifications read.
- `GET /notifications/preferences/` — the caller's category × channel matrix, merging stored
  overrides over catalogue defaults so the UI always has a full grid.
- `PUT /notifications/preferences/` — upsert the caller's overrides.

## Frontend and website

**React** — a **notification bell** in the authenticated app shell: an unread-count badge, a
dropdown list of recent notifications with read/unread styling, mark-one-read and
mark-all-read, and a deep link built from `data`. Unread count refreshes on a simple interval
(polling; no WebSocket). A **preferences page**: the category × channel grid of toggles backed
by `GET`/`PUT /preferences/`. `api/notifications.ts` is typed from the regenerated
`schema.d.ts`. Coherent unstyled placeholders a product restyles — not a design system.

**Astro** — no change; notifications are an authenticated product surface.

## Configuration

New env vars, documented in `.env.example` and confirmed to reach the services that read them
(`docker compose exec … printenv`, per AGENTS.md — documenting is not delivering):

- `NOTIFY_RENEWAL_LEAD_DAYS` (default `3`) — must reach **backend + worker + beat**, since the
  reminder scan runs on beat/worker. Added to the existing (Phase 3) worker/beat env-delivery
  guard from the first task, not at phase end.
- `VITE_NOTIFICATION_POLL_INTERVAL_MS` (frontend, sane default) — bell poll cadence.

`config/settings/prod.py` continues to fail loudly on missing secrets. The new
`domains.notifications` app and `tasks.notifications` module are registered in settings /
Celery autodiscovery; migrations run only in the `backend` service (`RUN_MIGRATIONS`), as
established — worker/beat do not migrate.

## Testing

Business logic tested through `domains/` with fakes (AGENTS.md), plus the real-stack e2e:

- **`FakeDeliveryQueue`** — records `enqueue` calls; no Celery in unit tests.
- **`emit` idempotency** — a repeated emit with the same key creates no duplicate
  `Notification` / `NotificationDelivery` rows (captured-count assertion with a
  deliberate-break check, the Phase 2/3 pattern).
- **Preference resolution** — stored override beats default; missing row uses the catalogue
  default; a disabled channel produces no row on that channel.
- **Fan-out** — multiple recipients × multiple channels produce exactly the expected rows;
  an in-app-disabled recipient still gets the email delivery and vice versa.
- **Delivery task** — renders the template pair, sends via a fake `EmailSender`, marks `SENT`;
  an already-`SENT` delivery is a no-op; a send failure re-raises for retry and records
  `attempts`/`FAILED`.
- **Email boundary** — `SmtpEmailSender` attaches the HTML alternative when `html` is passed
  and falls back to plain text otherwise; the `html` kwarg threads through `queued` / the
  `send_email` task.
- **API** — list/unread-count/mark-read/read-all scoped to the caller; a foreign id → 404;
  preferences round-trip (defaults merged, overrides upserted).
- **Architecture** — the notifications domain imports none of the forbidden layers/modules
  (covered by the existing AST scan once the domain exists).
- **Frontend (vitest)** — the bell renders unread state and marks read; the preferences grid
  loads defaults and submits overrides.
- **e2e (Playwright, real stack):** a DEBUG-only `emit_demo_notification` management command
  (mirroring `emit_paystack_webhook` / `issue_verification_token`) emits a `system.announcement`
  to the logged-in user; the test asserts the bell shows an unread notification, marks it read,
  and (with email enabled) that a `NotificationDelivery` reaches `SENT`. Re-verified from a
  cold volume (`down -v` then `up --build`), the Phase 1–3 discipline that surfaces
  migration-ordering and env-delivery defects a warm database hides.

## Acceptance criteria

Verified from a clean volume:

- [ ] All services healthy from empty; notification migrations apply cleanly on a cold database.
- [ ] Emitting an event fans out to in-app + email per the recipient's preferences; a disabled
      channel produces no delivery on that channel.
- [ ] A repeated emit with the same key creates no duplicate notification or delivery rows.
- [ ] The in-app bell shows unread count and list; mark-one-read and mark-all-read work and are
      scoped to the caller; a foreign notification id returns 404.
- [ ] The preferences page shows the full category × channel grid (defaults merged with
      overrides) and persists changes.
- [ ] An email delivery renders the HTML + text template and reaches `SENT`; a send failure
      retries and is recorded `FAILED`, never silently swallowed.
- [ ] The existing billing emails now flow through the pipeline as `billing.*` events (in-app +
      email), preference-gated; `reconcile` sends `billing.payment_received` on a recovered charge.
- [ ] Verification / reset / invitation emails still send via their existing inline path,
      unchanged and never preference-gated.
- [ ] The renewal-reminder beat task emits `billing.renewal_upcoming` once per period for a
      subscription renewing within `NOTIFY_RENEWAL_LEAD_DAYS`; a re-scan does not duplicate it.
- [ ] No domain imports `celery`, `django.template`, `django.core.mail`, or a delivery layer;
      the architecture tests pass.
- [ ] `NOTIFY_RENEWAL_LEAD_DAYS` confirmed delivered to **backend + worker + beat**.
- [ ] `.env.example` documents every new var and each reaches its reading service.
- [ ] `scripts/test.sh` passes in full, including the Playwright e2e — `All checks passed.`
- [ ] `sprint_status.md` updated to reflect Phase 4 complete and Phase 5 next.
