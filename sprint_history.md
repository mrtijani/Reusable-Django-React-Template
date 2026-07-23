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

<!-- Entries begin below. Phase 1's entry is added when Phase 1 closes (Task 16). -->

## Phase 3 — Billing

**Dates:** 2026-07-23 to 2026-07-24

### Scope completed

Two new domains — `billing` (`Plan`/`PlanEntitlement`, `Subscription` with a one-active-
per-org partial unique constraint, the entitlement catalogue and `resolve_entitlement`
free-tier fallback, and the full state machine: checkout, trial, activation, renewal,
grace, expiry, cancel, prorated plan change) and `payments` (`Payment`, `PaymentMethod`,
`Invoice`, `WebhookEvent`, all idempotent by provider reference / event id) — plus the
`integrations/paystack/` provider boundary (`PaymentGateway` protocol, a real Paystack
adapter behind `httpx`, a no-network `StubGateway` for dev/tests, and HMAC-SHA512 webhook
signing/verification). `billing.view`/`billing.manage` permissions with a data migration
backfilling existing organizations. Eight API endpoints (public plan catalogue; org-scoped
subscription/payments/invoices/checkout/verify/change/cancel; the flat, signature-verified
Paystack webhook). Four Celery tasks (renew, end-trials, expire, reconcile) on the beat
schedule, with transactional emails at each state-changing event. Frontend: OpenAPI-
generated types (replacing Phase 2's hand-written contracts), a React billing page
(subscribe/change/cancel, payment history, invoices), a checkout-return page, and an Astro
pricing page rendering the live plan catalogue. Closed out with a worker/beat env-delivery
guard, a `emit_paystack_webhook` DEBUG-only management command mirroring
`issue_verification_token`'s pattern, and a Playwright e2e that drives checkout from the
real billing page and replays a genuinely HMAC-signed webhook against the running stack.
431 backend tests; the warm-stack full gate is green (`All checks passed.`), including all
three Playwright specs (health, identity, billing).

### Decisions made

- **Org-scoped billing routes live under `/api/v1/orgs/<slug>/billing/...`**, not the spec's
  flat `/billing/subscription/` sketch, reusing `HasOrgPermission` + `get_organization` and
  inheriting 404-not-403 no-enumeration for free. The public plan catalogue and the webhook
  stay flat — neither has an organization in scope at request time.
- **The amount charged is always server-computed from the `Plan`** (or
  `BILLING_CARD_AUTH_AMOUNT` for a trial's card-auth hold), never taken from the request
  body; the client sends only a plan slug.
- **Two separate idempotency guards compose, deliberately not merged:**
  `payments.services.finalize_payment` is idempotent on `provider_reference` (a PENDING row
  transitions to terminal exactly once); `billing.services.activate_from_charge` is guarded
  separately by the subscription's own INCOMPLETE-only check. Verify and the webhook both
  call the same two guarded calls, so whichever arrives second — of two genuinely redundant
  delivery paths Paystack itself provides — is a no-op at both layers, not just one.
- **A malformed/garbage `metadata.subscription_id` resolves to `None`, never raises** —
  webhook metadata is attacker-influenced and must not be allowed to crash request handling
  before the delivery is durably recorded.
- **`trial_days=0` is the deliberate seam a non-trial e2e (or real free-tier launch) takes**:
  `start_checkout` puts a zero-trial plan straight into `INCOMPLETE`, charging the full
  amount immediately — the same path a signed `charge.success` webhook activates.

### Problems encountered

- **A WSL2 bind-mount crash (`Errno 5`) took the backend down mid-sprint**, requiring a
  Docker/WSL restart to recover; work resumed once the mount stabilized. The stack's
  anonymous `/app/.venv` (and `/app/node_modules`) volumes for `celery-worker`,
  `celery-beat`, and `frontend` were left stale afterward — pointing at a pre-crash image
  missing `httpx` (worker/beat) and a partial `node_modules` (frontend) — and needed
  `docker compose up -d --build --force-recreate --renew-anon-volumes` before Task 20's
  gate could even start; recorded here since the standard `--build` alone silently reused
  the stale anonymous volumes and did not surface it.
- **`record_payment`/verify: a PENDING payment never transitioned** — the first cut of
  `VerifyView` recorded a payment as PENDING at checkout but had no path that ever moved it
  to SUCCESS/FAILED on verify, so a completed charge stayed PENDING forever. Fixed by
  `finalize_payment` (a distinct create-or-transition service from `record_payment`,
  create-or-return-only) and wiring verify to call it before `activate_from_charge`.
- **`ChangePlanView` applied the plan switch before confirming the proration charge
  succeeded** — an early cut called `change_plan` first and charged after, so a declined
  card could leave an org upgraded on a bare 200. Fixed by charging first and only calling
  `change_plan` once the charge result confirms success.
- **The webhook crashed and silently dropped the delivery on a garbage
  `metadata.subscription_id`** — `Subscription.objects.filter(pk=subscription_id)` raised
  `ValueError`/`TypeError` for a non-numeric id, and because that happened before the
  `WebhookEvent` row was recorded, the 500 gave Paystack nothing to distinguish from a
  transient failure — a retry would hit the exact same crash. Fixed with a non-raising
  `_resolve_subscription` resolver, covered by a parametrized test over `"abc"`, `""`, and
  `None`.
- **`reconcile` never activated a subscription whose webhook simply never arrived** — the
  first cut only flipped stale PENDING payments to FAILED on timeout, silently leaving an
  org that legitimately paid (Paystack's redirect never fired, and the webhook was lost)
  stuck INCOMPLETE forever with no retriggering path. Fixed by having reconcile call the
  gateway's `verify_transaction` for stale-but-not-yet-failed payments and activate on a
  genuine success, proven by a test asserting the END state (`ACTIVE`), not just that the
  task completed.
- **Proration was missing an upper clamp** — the calculation could produce a charge larger
  than the new plan's full price for an upgrade requested very early in the current period,
  which is not a real-world proration outcome. Fixed by clamping the computed charge to the
  new plan's amount.
- **The whole-branch review found the activation guard was TOCTOU** — `activate_from_charge`
  was the one subscription mutator that did not re-`select_for_update`, and `create_invoice`
  was a bare `create`, so a truly concurrent verify+webhook was prevented from
  double-invoicing only *accidentally* by the `Invoice.number` unique collision. Fixed:
  `activate_from_charge` now re-locks and no-ops outside `{INCOMPLETE, TRIALING}`, and
  `Invoice.payment` became a `OneToOneField` with `create_invoice` using `get_or_create` — a
  real one-invoice-per-payment invariant instead of an accidental one. (The two *narrow
  crash-window* findings from the same review — a mid-webhook crash stranding a paid sub, and
  a renewal double-charge on worker kill mid-charge — are recorded under Deferred work as
  Phase 5 hardening, since both need structural verify-on-retry / dedup-on-processed work.)

### Deferred work

- Renewal/reconcile do not yet raise a distinct operator-facing alert on a genuinely failed
  Paystack call to the gateway itself (network/5xx) versus a declined card — both currently
  land the subscription in the same `past_due` grace path. Left for Phase 5's observability
  work.
- Invoice line items are a single flat entry (`{"description": plan.name, "amount": ...}`);
  itemized proration credits/debits on a plan-change invoice are not broken out separately.
- The Astro pricing page has no "select this plan" call-to-action wired to checkout yet — it
  renders the catalogue and links to registration; picking a plan happens after sign-in on
  the React billing page.
- **From the whole-branch review — two narrow asynchronous-delivery crash windows, left for
  Phase 5 hardening** (both need structural work, not a one-liner; neither corrupts money in
  the common path): (1) the webhook records the `WebhookEvent` (its own transaction) *before*
  running the handler, and dedups on *any* recorded event — so a hard crash between
  `finalize_payment` and `activate_from_charge`/`create_invoice` leaves a SUCCESS payment on
  an INCOMPLETE subscription that the retry dedups away and `reconcile` (which only scans
  `PENDING`) can't recover; fix by marking the event *processed* only after the handler
  succeeds and deduping on processed, or by widening reconcile to re-check
  non-`PENDING`-but-`INCOMPLETE` subscriptions. (2) `_renew_one`/`_end_trial_one` charge the
  gateway with no PENDING row pre-recorded, so a worker kill between `charge_authorization`
  and `finalize_payment` can double-charge the card on Celery redelivery; fix by pre-recording
  a PENDING row (as checkout does) and verifying-on-retry.
- `reconcile._reconcile_one` completes activation + invoice for a recovered INITIAL charge but
  does **not** send the "payment received" email that `VerifyView` and the webhook send —
  minor consistency gap, worth wiring in Phase 4/5.

### Technical debt

- `emit_paystack_webhook` and `seed_demo_plan` are DEBUG-only management commands that exist
  solely to make the webhook path and the plan catalogue reachable without a live Paystack
  account in dev/CI — they are deliberately outside the product's real command surface and
  should not be extended with more test-only affordances; a growing set of these is a sign a
  proper test-fixtures/factory layer is overdue.
- `WebhookEvent.payload` is stored as raw, unvalidated JSON; a schema-changing Paystack event
  shape would not be caught until the handler that reads specific keys runs.
- `PaymentMethod` supports exactly one default per organization; multiple saved cards or a
  per-payment-method choice at charge time is not modeled.

### Lessons learned

- **Idempotent record-writing is necessary but not sufficient for idempotent state
  transitions.** `record_payment`/`record_webhook_event` being idempotent did not, by
  itself, make subscription activation idempotent — each state-changing call needed its own
  already-terminal guard, and the bugs above are exactly the places one was missing.
- **A background sweep task needs an end-state assertion, not a doesn't-crash assertion** —
  `reconcile`'s original tests proved it ran without error while missing that it never
  actually fixed the case it existed to fix.
- **The Playwright gate runs its three specs 3-workers-parallel, which saturates this WSL2
  host** — the billing spec's webhook `POST` intermittently hit Playwright's 30s request
  timeout ("Request context disposed") under that concurrent load, while the same spec passes
  reliably run serially (`--workers=1`) and the webhook answers direct `curl`s in ~0.2s. A
  second, self-inflicted confound: repeated full-gate re-runs exhaust the register throttle
  (10/hr/IP), after which the *identity* spec starts failing at its register step too;
  flushing the throttle cache (`redis-cli -n 3 flushdb`) resets it. Both are host/harness
  environment effects, not product defects — worth knowing before chasing a "flaky" billing
  e2e as a code bug. A CI-friendly follow-up would pin e2e `workers` low on constrained hosts.
- **Stale anonymous volumes are a second, quieter failure mode after any Docker/WSL
  disruption**, distinct from a container simply being down — `docker compose up -d --build`
  reported success while replaying a pre-crash environment; `--renew-anon-volumes` is the
  fix and should be reached for on any post-crash `ModuleNotFoundError`/`ENOENT` that a
  normal rebuild doesn't explain.
- **The env-delivery guard's value compounds**: extending it from backend-only to
  backend+worker+beat this phase cost a few lines because it was already parameterized by
  the derived variable list — a lesson for Phase 4 to keep any new delivery target on the
  same derivation rather than a fresh hand-rolled check.

### Recommended next steps

Phase 4 — Communications: in-app notifications, email (the provider boundary already exists
from Phase 2/3's `integrations/email/`), user notification preferences, and background
delivery via Celery. Carry forward the idempotency-guard discipline from this phase's
webhook/verify work — notification delivery has the same at-least-once, must-not-duplicate
shape. Also carry forward checking Celery-reachable containers (not just the web process)
for every new env var from the very first task, rather than closing the gap at phase-end.

---

## Phase 2 — Identity and Access

**Dates:** 2026-07-22 to 2026-07-23

### Scope completed

Three domains — `accounts` (email-identified custom `User`, hashed single-use tokens,
registration/verification/authentication/password flows), `organizations`
(`Organization`/`Membership`/`Role`/`RolePermission`/`Invitation`, org creation with
system-role seeding, the last-owner rule, invitations, role CRUD), and `access` (a
code-declared permission catalogue and `resolve_permissions`). Cookie-based JWT auth
(httpOnly `access`/`refresh`, rotation + blacklist, CSRF), eleven auth endpoints, the
org-scoped endpoints behind `HasOrgPermission`, an email provider boundary
(`integrations/email/` behind a domain-declared `EmailSender`), and the shared API
foundation (error envelope, pagination, OpenAPI). React auth + org-management UI (API
client with CSRF/refresh coalescing, auth context, protected routes, auth screens, org
switcher/members/roles), Astro entry points, and a full-stack Playwright identity flow.
289 backend tests; re-verified from a cold volume.

### Decisions made

- **Tenancy:** users + organizations + memberships; roles scoped per org. Billing (Phase 3)
  attaches to the organization.
- **Sessions:** JWT in httpOnly cookies (XSS cannot exfiltrate), issued/rotated entirely in
  the delivery layer so a product can swap to opaque sessions without touching a domain.
- **RBAC:** database-stored custom roles over a code-declared permission catalogue; Owner's
  set is derived from the catalogue so Phase 3's `billing.*` extends it automatically.
- **Authorization:** enforced in the backend; a foreign/nonexistent org returns 404 not 403
  to avoid an enumeration oracle. Frontend gating is UX only.
- **Email boundary landed in Phase 2** (console/SMTP adapter behind the interface) so
  verification/reset work now; Phase 4 swaps the adapter, not the flows.
- **Accepted risk:** an invitation is consumed at registration by email match, before inbox
  proof (spec §5). Login is gated by verification so there is no early usable access, but
  invitation-squatting is possible — recorded in `AGENTS.md`, an explicit Phase 5 item.

### Problems encountered

- **The whole suite had been running under `config.settings.dev`, not `test`, since Phase 1**
  — Compose exports `DJANGO_SETTINGS_MODULE` and pytest-django ranks it above the ini key.
  So `CELERY_TASK_ALWAYS_EAGER` was never on and the fast hasher never used; `integrations`
  was also absent from `testpaths`, so 13 tests had never run. Fixed with `--ds` in addopts.
- **No Phase 2 environment variable reached any container** — `compose.yaml` hand-enumerated
  backend env vars, so every documented `EMAIL_*`/`AUTH_COOKIE_*`/`JWT_*` value was inert; an
  operator configuring SMTP would still have logged reset links to stdout. Switched to
  `env_file`, added a delivery guard to `scripts/test.sh`, and rewrote the Definition of Done
  to require delivery, not just documentation.
- **The same read-modify-write race appeared four times** (token consume, last-owner check,
  slug creation, invitation supersede) — plan code predating the first fix. Each closed with
  `transaction.atomic` + `select_for_update` (or a DB constraint), proven by captured-SQL
  tests with deliberate-break checks.
- **A CSRF hole in the org views** — the plan's view classes inherited plain `APIView`, unsafe
  with cookie auth. Caught in review; all org views now inherit CSRF protection.
- **The plan's frontend contracts were stale** — written before Task 15a finalized `/auth/me/`
  — and were corrected seven times across Tasks 17–19 (payload shape, register fields, the
  reset-password field name, PUT-vs-PATCH, catalogue shape). Implementers caught these before
  shipping broken code by verifying against the serializers.
- **An import-linter exemption was added to hide an `api → tasks` edge** and rejected as the
  contract-evasion pattern Phase 1 also caught; replaced with Celery dispatch-by-name.
- The e2e spec's `node:child_process` import broke the frontend typecheck (the root tsconfig
  had no Node types); split e2e into its own Node tsconfig. Caught by the clean-volume gate.

### Deferred work

- Frontend types are still hand-written; Phase 3 should generate them from the OpenAPI schema.
- Delete-role UI (backend supports it; spec §7 scoped the editor to create/edit/assign).
- The env-var delivery guard checks only the backend container, not worker/beat.

### Technical debt

- `RolePermission.permission` is an unvalidated `CharField`; `catalogue.validate_all` is the
  only gate, so a retired permission string could survive on an old row.
- CSRF failures return Django's plain 403, outside the `{"error":{...}}` envelope; the
  frontend special-cases it.
- Login has a timing oracle (an unknown email skips the password hash).
- `ForgotPasswordPage`'s neutrality catch-all also masks a genuine 500.

### Lessons learned

- **A green suite proves less than it looks.** The dev-settings and undelivered-env-var
  defects both passed every check for a phase-plus before anyone probed the actual runtime.
- **Writing complete inline code for all tasks up front bakes in drift.** The frontend code
  in the plan contradicted the backend code because both were authored speculatively before
  either ran. The fix is a single source of truth: derive the frontend contract from the
  backend schema, and encode established patterns as defaults so they can't be re-violated.
- **Integration bugs hide from mocked unit tests.** The real-stack e2e surfaced a CSRF-secret
  race and a StrictMode double-submit that every mocked test passed through.
- **Verify from a cold volume.** The `AUTH_USER_MODEL` swap and migration ordering are exactly
  what a warm database hides — the same class of failure Phase 1 recorded.

### Recommended next steps

Phase 3 — Billing: plans, subscriptions, entitlements, payment records, Paystack behind the
`integrations/` provider boundary (the import contract now enforces that a domain cannot
import a vendor SDK), and webhook processing. Attach billing to the organization. Generate
the frontend types from the OpenAPI schema rather than hand-writing them.

---

## Phase 1 — Project Foundation

**Dates:** 2026-07-22 to 2026-07-22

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

- **`postgres:18` volume path persisted nothing (Task 1).** The initially planned data
  directory did not match where the image actually writes its cluster, so a restart of the
  container came back empty. Corrected the mount path against the actual image behavior
  rather than the plan's assumption.
- **`python -m importlinter.cli lint` is a silent no-op (Task 6).** The plan's invocation
  exits 0 having checked nothing — it needs the `lint-imports` entry point. Combined with a
  second plan error (`root_package = "."`, which import-linter rejects outright), the
  architecture-contract test would have shipped green while enforcing nothing. Both were
  caught by manually inspecting output, not by the test failing.
- **`django.http` cannot be listed as a forbidden external subpackage in an import-linter
  contract (Task 6).** Import-linter's "forbidden" contract type only applies to first-party
  modules within the checked root packages, not arbitrary third-party submodules. The
  restriction on domains reaching into Django's request/response layer was moved into a
  second, AST-based test in `tests/test_architecture.py` instead — it walks each domain
  module's AST for `django.http` / `rest_framework` imports directly. Also had to narrow an
  over-broad `"django"` forbidden-import entry that would have blocked Phase 2's domain
  models from importing `django.db` at all.
- **`MigrationSchemaMissing` race when three services migrate at once (Task 9).** Task 7's
  design ran `manage.py migrate` from the entrypoint of backend, celery-worker, and
  celery-beat alike, on the theory that Django's Postgres advisory lock would serialize them
  safely. On a genuinely fresh volume it doesn't: the advisory lock itself requires the
  `django_migrations` table to exist, so the first process to reach the lock can crash
  before that table is created while a sibling is mid-create. This is a real bug that
  reached a running stack, not a hypothetical — it was caught in Task 9's full-stack
  verification and disproves the Task 7-time adjudication that the advisory lock alone was
  sufficient. Fixed with a `RUN_MIGRATIONS` environment guard so only the backend service
  ever runs migrations; celery-worker and celery-beat start straight into their command.
- **Astro's dev lock outlives its container (Task 12).** `.astro/dev.json` is written into
  the bind-mounted `website/` directory. If the website container is stopped without a clean
  shutdown, the lock file survives on the host and blocks the next `astro dev` from starting
  — reproducible on a plain `docker compose up -d --build` with no other intervention. The
  implementer's first instinct, `astro dev --force`, made it worse: container PIDs collide
  across restarts, so Astro's own force-kill logic ends up sending itself a SIGTERM (exit
  143). Fixed by having the Compose `command` remove the lock file before starting Astro on
  every boot (`rm -f .astro/dev.json && pnpm dev`), rather than relying on Astro's own
  recovery.
- **`typescript@^6.9.0` in the plan does not exist (Task 11).** Only `6.0.2`/`6.0.3` were
  ever published on the 6.x line; the plan's version was fabricated. Repinned to `^6.0.2`
  and verified `astro check` runs clean under it.
- **A fix attempt hid a real dependency edge from the linter instead of removing it (Task
  8).** To make Celery's task autodiscovery "lazy" without an explicit `api -> tasks` import,
  an early fix used eager import plus an `importlib` string lookup — which does still import
  the task modules, just via a path the import-linter's static analysis doesn't follow. That
  is contract evasion, not compliance: the dependency the contract exists to catch was still
  there, just laundered past the tool. It was caught in review and replaced with Celery's
  native lazy discovery (callable task packages, `related_name=None`), verified by asserting
  that importing `config.celery` does not import any task module.

### Deferred work

- CI pipeline (GitHub Actions) — deferred to Phase 5.
- Template initialization script (`scripts/init`) — deferred to Phase 5, once the full set
  of placeholders across all phases is known.
- Non-root `USER` and an image-level `HEALTHCHECK` in all three Dockerfiles (backend,
  frontend, website).
- No database retry loop in `backend/entrypoint.sh` — the container crash-loops rather than
  waiting if the database blips on startup.
- A dedicated one-shot migration service, instead of migrating inside the backend
  entrypoint.
- The unauthenticated health endpoint exposing per-component status
  (`backend/api/v1/views.py`) — tracked as the explicit Phase 5 security item above.
- `backend/config/settings/prod.py` sets `SECURE_SSL_REDIRECT = True` without
  `SECURE_PROXY_SSL_HEADER`. Behind any TLS-terminating load balancer, Django sees `http`,
  redirects, and the client loops forever — the most common Django-behind-a-proxy failure,
  and every generated product will deploy behind one.
- Prettier is absent from both JS workspaces; `website/` has no linter beyond `astro check`.

### Technical debt

- `tasks/demo.py` and the `health` domain's demo status page are placeholders. The demo
  tasks should be deleted once real tasks exist.
- Polling-based file watching costs CPU. If it proves painful, the hybrid dev mode
  (infrastructure in Docker, applications on the host) is the documented fallback.
- `backend/integrations/probes.py`: `probe_database` lacks the broad try/except its sibling
  probes (`probe_redis`, `probe_celery`) have. Contained by `domains/health/services.py`'s
  `_run` wrapper, so this is an asymmetry, not a defect.
- `backend/api/v1/serializers.py`: `HealthReportSerializer` is a 1:1 passthrough of a
  hand-built dict — ceremony until the endpoint grows.
- `compose.yaml`: `celery-beat`, `frontend`, and `website` have no healthcheck, so
  `docker compose ps` reports only "running" for them, not "healthy".
- `frontend/src/api/health.ts`: `fetchHealth` does not guard `response.json()`; a non-JSON
  response body surfaces as a confusing `SyntaxError` rather than a clear error.
- `frontend/src/api/health.test.ts`: the base-URL test asserts only
  `stringContaining('/api/v1/health/')`; it does not verify that `VITE_API_BASE_URL` was
  actually substituted into the request URL.
- `backend/tests/test_settings.py`: relies on `importlib.reload` plus CPython evicting a
  module that raised during import — fragile if more settings tests are added.
- `backend/tests/test_architecture.py`: captures subprocess output with `text=True`, which
  decodes as cp1252 on Windows; could obscure a violation message rather than fail loudly.
- `.env.example`: `INTERNAL_API_BASE_URL` is documented but currently read by no service —
  it is pedagogy, not live configuration.

### Lessons learned

- **A tool that runs and exits 0 is not the same as a tool that checked anything.**
  `python -m importlinter.cli lint` and the fabricated `typescript@^6.9.0` pin both looked
  fine until someone read the actual output or tried to resolve the actual version. Trust the
  content of the output, not the exit code, especially for tools new to the stack.
- **"An advisory lock makes concurrent migration safe" was an assumption that needed to be
  tested against a genuinely fresh volume, not reasoned about from documentation.** The
  Task 7 adjudication was wrong specifically because it was never run against `down -v`.
  Task 9's full clean-state verification is what caught it — this task (16) repeats that
  same clean-state discipline for exactly this reason.
- **When a fix makes a contract-checking tool go quiet instead of making the underlying
  problem go away, that is a regression, not a fix.** The `importlib` string-lookup workaround
  in Task 8 passed the import-linter contract while defeating its purpose; the review step
  that caught it was more valuable than the tool itself in that moment.
- **State written into a bind mount by a dev server can outlive the container that wrote
  it, on any OS, but is far more likely to bite under Windows bind mounts** where file
  locking and process-identity semantics differ from the container's Linux view. The Astro
  lock file and the previously-committed `celerybeat-schedule` files are the same category
  of problem: a dev tool's runtime state leaking into a location that persists and is
  version-controlled by default.
- **Untracked, gitignored files are not the same as files that were never committed.**
  `celerybeat-schedule{,-shm,-wal}` had already been committed before anyone noticed; fixing
  it required both a gitignore entry and an explicit `git rm --cached`, not just the former.

### Recommended next steps

Phase 2 — Identity and Access. Brainstorm and write a spec before implementing.
Authentication, user management, roles and permissions, protected APIs and frontend routes.
The `domains/` layering and the `integrations/` boundary established here are the patterns
Phase 2 should follow.
