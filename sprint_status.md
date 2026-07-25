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
| **5 — Design system & UI** | **Tokens, themes, primitives, responsive shell, SaaS marketing site** | **✅ Complete** |
| 6 — Production readiness | Health, logging, security review, deploy docs, perf, validation | ⬅ Next |

## Current priority

Begin Phase 6 — Production readiness. Health checks, logging, security review, deployment
docs, performance review, and validation against a real sample product. Brainstorm and write
the spec, then the plan, before implementing.

Things to carry into Phase 6's planning, learned in Phase 5:

- **A gate that scans source needs its scanner exercised against the codebase's real style,
  not just a fixture.** The primitive-drift gate's first cut matched raw controls only when the
  element name and its closing delimiter sat on one line; the pages it guards use multi-line
  JSX, so the scanner found zero violations and would have rubber-stamped incomplete restyling
  when re-enabled. Only a review that ran the scanner over the actual pages (32 real violations,
  not 0) caught it. Any Phase 6 gate (log-format, secret-scan, etc.) must be proven to FIRE on
  the real tree, not just a planted fixture.
- **"Semantic tokens only" needs the gate to cover every property that carries a design
  decision, not just the obvious ones.** The hardcoded-values gate scanned colours and the
  spacing/type scale but not `animation`/`transition` durations, so a literal `700ms` slipped
  through the first primitive. Durations are design tokens too; the gate was extended. Phase 6
  should assume any new "must come from config" rule has blind spots until the enforcement is
  itself adversarially tested.
- **Mobile responsiveness is only real if it's gated.** The 375×667 overflow e2e caught three
  genuine bugs that passed every unit test and every desktop check — a Table card-stack whose
  `<table>`/`<tbody>` kept UA `display:table` while rows went to flex, and two untruncated
  identity strings (org name, account email) in the header. "Looks responsive" and "asserted
  non-overflowing at 375px" are different claims; keep the assertion.
- **Contrast is a correctness property, measured not asserted.** Measuring every semantic
  foreground/background pair surfaced two dark-theme pairs below WCAG AA (text-on-accent 3.68,
  danger-text 4.29); both were fixed in `design/tokens.css` and re-measured to ≥4.5. Phase 6's
  security/quality review should re-measure if the palette is touched.
- **The design system is rebranded from one file.** A generated product changes
  `design/tokens.css` (and runs `scripts/sync-tokens.sh`) to restyle both the React app and the
  Astro site — no component edits. Phase 6 deployment docs should point at this as the
  intended customization surface.

## Blockers

None.

## Phase 5 acceptance — verified from a clean volume

Re-verified after `docker compose down -v && docker compose up -d --build` (a cold database,
which is what surfaces migration-ordering failures a warm one hides). All 7 services came up
healthy from empty. Backend suite 521, frontend vitest 170 (all four gates included), website
`astro check` + build (17 routes), and the full Playwright e2e — desktop **and** the new 375×667
mobile project — **36/36** run serially. The rebrand claim was verified by hand: editing only the
accent ramp in `design/tokens.css` and running `scripts/sync-tokens.sh` visibly restyled both the
React app and the Astro site with no component edited, then reverted clean.

Note on the e2e: the mobile project doubles the register-heavy flows, pushing a full run's ~10
registrations against the deliberate `register_ip: 10/hour` throttle. The throttle is a real
security control kept in production; test isolation (a Playwright global-setup clearing the
rate-limit cache before the suite) is what keeps the gate deterministic. Every spec also passes
in isolation. On this WSL2 host the parallel e2e run still intermittently times out register/
webhook steps under `docker compose exec` latency (documented Phase 3/4 behaviour); the serial
run is clean.

- [x] Editing only `design/tokens.css` (accent ramp) + sync visibly rebrands both the React app and the Astro site — verified by hand
- [x] Every Phase 1–4 React screen styled through the primitives; the re-enabled primitive-drift gate reports **0** raw controls in `frontend/src/pages/`
- [x] Dark mode toggles, persists across reload, respects `prefers-color-scheme`, no flash on load; shared `app-theme` key across app and site
- [x] Every marketing page renders; blog/resources index+detail work; `/rss.xml` valid; both legal pages carry the "Placeholder text" notice
- [x] All identity and billing e2e flows pass at 375×667 with **no horizontal overflow** on any visited page (11 marketing routes + the authenticated app)
- [x] All four gates pass (token-drift, no-hardcoded-values incl. literal-duration, primitive-drift real-scan, mobile-overflow), and each deliberate-violation companion fails when its violation is planted
- [x] `docs/design-system.md` records measured WCAG AA contrast for both themes; two sub-AA dark pairs found and fixed in `design/tokens.css`
- [x] `/design` renders every primitive in both themes and is **absent** from the production build (`grep -rl DesignShowcase dist` → nothing)
- [x] All seven services healthy from a cold volume
- [x] `scripts/test.sh` gate green section by section (backend, frontend gates+units, website check+build, e2e serial 36/36)
- [x] `CLAUDE.md`, `AGENTS.md`, `sprint_status.md` renumber the security review to Phase 6
- [x] `sprint_status.md` updated to reflect Phase 5 complete and Phase 6 next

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
