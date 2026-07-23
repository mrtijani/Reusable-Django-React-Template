# Sprint Status

**Active sprint:** Phase 2 — Identity and Access
**Spec:** `.superpowers/sdd/` (per-task briefs and reports)

## Objective

Phase 1 delivered a walking skeleton: all seven Compose services boot healthy, and a
single health check flows end to end from the React app through the layered Django
backend to PostgreSQL, Redis, and Celery. See `sprint_history.md` for the full Phase 1
record. Phase 2 adds authentication, organizations, and RBAC on top of that skeleton.

## Current priority

Part A (Tasks 1-9, backend identity core) is complete. Tasks 10-14 (organizations
models, the permission catalogue, organization creation with the last-owner rule,
invitations/role CRUD, and the org-scoped HTTP surface with `HasOrgPermission`) are
complete. Task 15 (registration creates an organization, and pending invitations
convert on registration) is complete. Task 15a (`/api/v1/auth/me/` now carries
organization context — memberships, active organization, resolved permissions) is
complete. This closes Part B (backend identity and access). Task 16 (the API client
— `frontend/src/api/client.ts` — with CSRF and coalesced refresh) opens Part C and is
complete. Task 17 (`AuthProvider`, `<ProtectedRoute>`, and `usePermission`, hydrating
session state from `/auth/me/` via that client) is complete. Task 18 (the login,
register, verify-email, forgot-password, and reset-password screens, wired into
routing at the app root) is complete. Task 19 (the organization switcher, member
list with invite and role assignment, and role editor rendering the permission
catalogue as checkboxes, mounted at `/orgs`, `/orgs/:slug/members`, and
`/orgs/:slug/roles`) is complete. Task 20 (unstyled `/register` and `/login`
entry points on the Astro public site, plus a landing-page link, all linking
into the React app via the already-documented `PUBLIC_APP_URL`) is complete.
Next: Task 21 — see `.superpowers/sdd/` for its brief. Task 21 closes out
Phase 2.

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
- Task 8: Exposed eleven endpoints under `/api/v1/auth/` — `csrf/`, `register/`,
  `verify-email/`, `resend-verification/`, `login/`, `logout/`, `refresh/`, `me/`,
  `change-password/`, `forgot-password/`, `reset-password/`. Views are orchestrators
  only: validate payload shape, call one `domains.accounts.services` function,
  translate the domain error to an HTTP status, set or clear cookies. Tokens are
  returned in httpOnly cookies and never in a response body, so CSRF protection is
  mandatory — every unsafe endpoint inherits `CsrfProtectedAPIView`, and `csrf/`
  seeds the readable `csrftoken` cookie a cold browser needs before its first POST.
  `forgot-password/` and `resend-verification/` always answer 204 so neither is an
  account-enumeration oracle. Logout blacklists the refresh token rather than merely
  clearing cookies, and password reset clears cookies so it ends existing sessions.
  Throttles (`api/v1/throttling.py`) are keyed on IP *and* email, with rates in
  `REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"]` so operators can tune them without a code
  change. Adds `EMAIL_VERIFICATION_URL`, `PASSWORD_RESET_URL`, and
  `CSRF_TRUSTED_ORIGINS` to `.env.example`. See `.superpowers/sdd/task-8-report.md`.
  An import-contract exemption added during this task was rejected and replaced: the
  queued email adapter now dispatches by task name via the Celery registry, so
  `integrations/email/queued.py` imports nothing from `tasks` and the contract passes
  with zero exemptions.
- Task 9: Made the provider-boundary rule executable. `domains/**` can no longer import
  `jwt`, `celery`, `rest_framework_simplejwt` (import-linter contract), or
  `django.core.mail`, `smtplib` (the AST test in `backend/tests/test_architecture.py`,
  which covers what import-linter cannot express: external subpackages and stdlib).
  Both the `import x` and `from x import y` forms are caught — the scan previously
  missed `from django.core import mail` entirely. `AGENTS.md` no longer claims the
  boundary is unenforced. This closes the gap `sprint_history.md` flagged before
  Phase 3 introduces Paystack.
- Task 10: Added the `domains/organizations` app — `Organization`, `Membership`,
  `Role`, `RolePermission`, `Invitation`. Models only: role seeding, the last-owner
  rule, the permission catalogue, and invitation logic belong to Tasks 11-13. The
  three uniqueness constraints (`Membership` user+organization, `Role` org+name,
  `RolePermission` role+permission) are enforced by the database and proven by tests
  that assert `IntegrityError`, not Python-level behaviour. `Invitation` deliberately
  does not reuse `domains.accounts.models.TokenBase`, whose `user` FK is non-null —
  an invitation is keyed on an email address that may have no account yet.
- Task 11: Added `domains/access` — the code-declared permission catalogue
  (`catalogue.py`) and org-scoped permission resolution (`services.py`). `access` is
  not a Django app: it owns no models, so nothing is registered in `INSTALLED_APPS`.
  `catalogue.py` is a leaf that imports nothing from `domains/`, so both
  `domains/organizations` (Task 12) and `domains/access/services.py` can depend on it
  without a cycle — this supersedes the original spec's claim that `access` imports
  `organizations` one-way (recorded as Amendment 1 in the design doc). The vocabulary
  is exactly `org.view`, `org.manage`, `org.delete`, `org.members.view`,
  `org.members.invite`, `org.members.remove`, `org.roles.view`, `org.roles.manage` — no
  `org.members.manage`; assigning a role is gated on `org.roles.manage` (Task 14).
  `resolve_permissions` proves both that a non-member and an `INVITED` (not yet
  accepted) member resolve to the empty set — an unaccepted invitation is not
  membership. `has_permission` validates the permission string first, so a misspelt
  check site raises `UnknownPermission` rather than silently denying forever. Role CRUD,
  invitations, `create_organization`, system-role seeding, and the last-owner rule
  remain out of scope for this task (Tasks 12-14).
- Environment delivery (not a numbered task): `compose.yaml` enumerated backend
  environment variables by hand, so **none** of Phase 2's settings reached any
  container — `EMAIL_HOST`, `EMAIL_BACKEND_ADAPTER`, every `AUTH_COOKIE_*` and `JWT_*`
  value was documented in `.env.example` and inert. An operator configuring SMTP would
  still have had reset links written to stdout. `backend`, `celery-worker`, and
  `celery-beat` now take `env_file`, with `environment:` retained only for per-service
  overrides so `RUN_MIGRATIONS` stays backend-only. `scripts/test.sh` and
  `scripts/test.ps1` gained a guard that fails when a documented variable does not
  reach the container. The root cause was `AGENTS.md`'s Definition of Done, which
  asked only that a variable be *documented*; it now requires delivery.

- Task 12: Added `domains/organizations/services.py` — `create_organization`,
  `remove_member`, `assign_role`, and `system_role`. `create_organization` seeds the
  three system roles (`Owner`, `Admin`, `Member`; `is_system=True`) inside the same
  transaction as the organization and its creator's membership, so an organization
  can never exist without an Owner. Role permission sets are derived from
  `domains.access.catalogue` rather than hand-listed — Owner gets `catalogue.ALL`,
  Admin gets everything except `org.delete`, Member gets `catalogue.VIEW_PERMISSIONS`
  — so a future `billing.*` permission reaches these roles without editing this
  module. Slugs are generated with `django.utils.text.slugify` and a numeric-suffix
  collision loop (`acme`, `acme-2`, `acme-3`, ...), with a fallback slug for names
  that slugify to nothing (non-Latin scripts, punctuation only). The last-owner rule
  is enforced in `remove_member` and `assign_role` — both refuse an operation that
  would leave an organization with no `ACTIVE` Owner; an `INVITED` Owner does not
  count as cover. This is a domain-service rule, not a view-level check, so it holds
  identically for an API call, the Django admin, or a management command. See
  `.superpowers/sdd/task-12-report.md`.
  Deviation from the brief: the brief's literal code typed `user`/`owner` parameters
  as `django.contrib.auth.base_user.AbstractBaseUser` and test fixtures as `object`
  (via `get_user_model()`). Under this project's `mypy` config, `Membership.user`
  resolves via django-stubs to the concrete `domains.accounts.models.User`, so both
  failed `mypy --strict`-equivalent checks. Fixed by importing
  `domains.accounts.models.User` directly for typing, matching the existing
  precedent in `domains/access/services.py` and every accounts test fixture. No
  behavioural change; only type annotations and imports differ from the brief.
  Post-merge review found and fixed three issues, all addressed in the same
  branch: (1) the last-owner check in `remove_member`/`assign_role` had a
  TOCTOU race — two concurrent transactions each acting on a different one of
  the last two Owners could each pass the count check and both commit,
  stranding the organization with zero Owners. Fixed the same way as
  `domains.accounts.tokens.consume`: `Membership.objects.select_for_update()`
  now locks every ACTIVE Owner membership in the organization (not the
  `Organization` row itself, which would over-serialize unrelated writes)
  before counting, inside the existing `transaction.atomic()`. Proven with a
  `CaptureQueriesContext` test asserting the query is `SELECT ... FOR UPDATE`,
  confirmed to fail when the lock is removed. (2) `_unique_slug`'s `.exists()`
  pre-check had the same TOCTOU shape for organization creation; two identical
  names created concurrently could both pass the check and collide on the
  slug's `unique=True` constraint, raising a raw `IntegrityError`. Replaced
  with `_create_with_unique_slug`, which treats the database constraint as the
  source of truth: each candidate slug is attempted in its own savepoint and a
  collision retries with the next candidate, so no `IntegrityError` escapes
  the domain. (3) Documented, in `AGENTS.md` ("The user-model split: FKs vs.
  type annotations"), the now-twice-repeated convention that model FKs
  reference `settings.AUTH_USER_MODEL` while service-layer type annotations
  import the concrete `User` — and reconciled `organizations/models.py`'s
  docstring, which had overstated the decoupling. See
  `.superpowers/sdd/task-12-report.md`, "Fix: three review findings," for
  full detail. Backend suite is now 157 tests (156 plus 1 new lock-assertion
  test); no test was weakened or removed.

- Task 13: Extended `domains/organizations/services.py` with invitations and custom
  role management: `invite_member`, `accept_invitation`, `revoke_invitation`,
  `create_role`, `set_role_permissions`, `delete_role`, and `INVITATION_LIFETIME`
  (14 days). Invitation tokens reuse `domains.accounts.tokens.hash_token` — already
  public since Task 2 for exactly this reason — rather than a second SHA-256 call
  site; `Invitation` cannot subclass `TokenBase` because its `user` FK is non-null and
  an invitation is keyed on an email address that may have no account yet. Inviting an
  address with an existing account creates a `Membership` in `INVITED` status
  alongside the `Invitation` row; an unknown address gets only the `Invitation`, which
  converts on registration (Task 15). `accept_invitation` verifies the accepting
  user's email matches the invited address, refusing a leaked link claimed by a
  different account. Role writes (`create_role`, `set_role_permissions`) validate
  every permission against `domains.access.catalogue.validate_all`, so a typo is a
  write-time error, not a permission that silently grants nothing forever. System
  roles (`is_system=True`) are immutable — `set_role_permissions` and `delete_role`
  both raise `SystemRoleImmutable` — so Owner can never be edited into losing
  `org.delete` and locking every human out.
  Concurrency: `accept_invitation` has the identical time-of-check/time-of-use shape
  already fixed twice this phase (`tokens.consume`, the last-owner rule). Two
  concurrent callers presenting the same raw token could both read `accepted_at` as
  `None` before either writes it, double-accepting a single-use invitation. Fixed with
  `Invitation.objects.select_for_update()` inside the existing `transaction.atomic()`,
  proven by a `CaptureQueriesContext` test asserting the lookup is `SELECT ... FOR
  UPDATE`; confirmed to fail when the lock is removed. Also confirmed by deliberate
  removal that the single-use test and the system-role-immutability test genuinely
  fail without their respective protections (not passing for the wrong reason).
  Deviation from the brief, matching the Task 12 precedent: `invited_by` and `user`
  parameters are typed `domains.accounts.models.User`, not
  `django.contrib.auth.base_user.AbstractBaseUser`, and test fixtures/imports follow
  suit — django-stubs resolves `Membership.user`/`Invitation.invited_by` to the
  concrete `User` regardless of annotation, so `AbstractBaseUser` fails mypy. No
  behavioural change. Backend suite is now 182 tests (157 plus 25 new — 15 invitation
  including the lock-assertion, 10 role). See `.superpowers/sdd/task-13-report.md`.

- Task 13 review fixes: closed a gap where re-inviting a still-pending address created
  a second, independently-valid `Invitation` token — `revoke_invitation` only revokes
  the row it is handed, so an admin revoking the invitation they can see left an
  earlier token live and acceptable. `invite_member` now supersedes (deletes) any
  prior pending invitation for the same `(organization, email)` pair before creating
  the new one, holding `select_for_update()` on the affected rows exactly like
  `accept_invitation` and the last-owner rule. A partial unique constraint,
  `uniq_pending_invitation_per_org_and_email` (on rows where `accepted_at IS NULL`),
  backstops the one race `select_for_update()` cannot cover on its own — two
  concurrent first-ever invites for an address with nothing yet to lock — and
  `invite_member` retries once on the resulting `IntegrityError`, the same pattern
  `_create_with_unique_slug` established in Task 12. The `Membership` upsert inside
  `invite_member` now also catches `IntegrityError` from the `(user, organization)`
  unique constraint and updates the winning row in place instead of letting a raw
  `IntegrityError` escape the domain. Also fixed every `pytest.raises(Exception)` in
  the backend (three: `domains/organizations/tests/test_roles.py`,
  `domains/accounts/tests/test_models.py`, `backend/tests/test_settings.py`) — each
  now asserts the specific exception the code raises (`IntegrityError` for the two
  constraint tests; `RuntimeError`, `MissingSecretError`'s stable base class not
  redefined by `importlib.reload()`, for the settings tests) and the now-redundant
  `noqa: B017` comments were removed. Both fixes were confirmed to genuinely bite:
  the new supersede test fails against the old unconditional-create behaviour (with
  the DB constraint even catching it as a raw `IntegrityError`, since the constraint
  alone already closes part of the gap), and
  `test_role_names_are_unique_within_an_organization` fails with "DID NOT RAISE
  IntegrityError" when its constraint is removed. Backend suite is now 185 tests (182
  plus 3 new — reinvite-supersedes, case-insensitive acceptance,
  membership-upsert-race). See `.superpowers/sdd/task-13-report.md`, "Fix: three
  review findings."

- Task 14: Exposed the organizations domain over HTTP. `api/v1/permissions.py` adds
  `HasOrgPermission(permission)` — a factory returning a `BasePermission` *subclass*,
  because DRF's `get_permissions` instantiates every entry in `permission_classes`, so
  a configured instance placed there would be called rather than used. The class
  decides nothing: it resolves the URL's `<slug>` to an ACTIVE membership and defers to
  `domains.access.services.has_permission`. The 404-versus-403 rule is enforced there
  once, for every org-scoped endpoint: a non-existent organization, an organization the
  caller does not belong to, and an organization the caller is only *invited* to all
  return a byte-identical 404, because a 403 would confirm the organization exists and
  turn slug guessing into tenant enumeration. 403 means only "you are a member and lack
  this specific permission". `get_organization(request)` hands the view the row the
  permission class already resolved, so a view cannot authorize one organization and
  then operate on another.
  Nine endpoints under `/api/v1/orgs/`: `GET/POST /`, `GET permissions/`,
  `GET <slug>/`, `GET <slug>/members/`, `POST <slug>/members/invite/`,
  `DELETE <slug>/members/<user_id>/`, `PUT <slug>/members/<user_id>/role/`,
  `GET/POST <slug>/roles/`, `PUT/DELETE <slug>/roles/<role_id>/`. `permissions/` is
  routed before `<slug:slug>/` or the slug pattern swallows it, and it returns
  `{"permissions": [...]}` — a wrapped object, deliberately unpaginated, because a
  code-declared vocabulary is not a queryset and a page 2 nobody fetches would silently
  hide permissions from the role editor. Assigning a role to a member is gated on
  `org.roles.manage`; there is deliberately no `org.members.manage` permission, since
  deciding what a role means and deciding who holds it are the same power.
  Views are orchestrators: validate payload shape, call one domain service, translate
  the refusal. `api/v1/orgs/exceptions.py` is the whole mapping, subclassing
  `CodedAPIException` exactly as `api/v1/auth/exceptions.py` does — `last_owner_removal`,
  `system_role_immutable`, `role_in_use`, `already_a_member` (409, since the request is
  well-formed and the caller authorized; the conflict is about organization state),
  `invalid_invitation` (400), `not_a_member` (404), `unknown_permission` (400). Those
  classes always send their own `default_detail` and never the domain's message:
  `InvalidInvitation` carries different text for the unknown / expired /
  already-accepted / wrong-recipient cases, and forwarding it would rebuild the
  invitation-probing oracle the uniform exception type exists to prevent.
  Deviations from the brief, both deliberate: (1) The brief's Step 8 asked to extend a
  `{exception: (status, code)}` table in `api/v1/errors.py`. No such table exists —
  Task 6 established `CodedAPIException` subclasses instead — so the organizations
  errors follow that precedent. (2) The brief's views inherited plain
  `APIView`/`GenericAPIView`. With cookie authentication that is a CSRF hole, which
  `api/v1/auth/csrf.py` explicitly warns against, so `csrf.py` was promoted to
  `api/v1/csrf.py` (it is an API-wide rule, not an auth-package one), gained
  `CsrfProtectedGenericAPIView`, and every org view inherits one of the two. A test
  asserts an unsafe org request without `X-CSRFToken` is rejected. (3) The invitation
  link is built from a new `INVITATION_URL` setting (delivered via `.env.example` and
  `env_file`), not `request.build_absolute_uri()` — the link must land on the React
  app, and the API's own host frequently is not that host. `QueuedEmailSender` is
  injected, matching `api/v1/auth/views.py`, so an unreachable mail provider cannot
  stall an invite.
  64 new tests. The authorization matrix is parametrised over all nine org-scoped
  endpoints and asserts three things for each: a member holding every permission
  *except* the required one gets 403 (granting all-but-one, so a view wired to a
  plausible-but-wrong permission fails), a non-member gets 404, and an anonymous caller
  gets 401. Confirmed genuinely load-bearing by deliberately making `_resolve` fall
  through for non-members: 13 tests failed with 403 where they expect 404. Backend
  suite is now 249 tests. See `.superpowers/sdd/task-14-report.md`.
- Task 14 review fixes (four findings, same branch): (1) `_resolve` in
  `api/v1/permissions.py` had reimplemented the "an INVITED member is not a member"
  predicate as its own queryset, duplicating what `domains.access.services.resolve_permissions`
  already encoded — a future `Membership.Status` value could silently diverge the two.
  Added `domains.access.services.is_active_member(*, user, organization) -> bool`, the
  one place that rule now lives, and `_resolve` calls it instead of building a query.
  Unit-tested for active, invited, non-member, and anonymous. (2) The CSRF regression
  guard covered one non-org-scoped route (`POST /`). Parametrised a CSRF assertion over
  the six unsafe org-scoped entries in `ENDPOINTS` (invite POST, member DELETE, member-role
  PUT, roles POST, role PUT, role DELETE) using `APIClient(enforce_csrf_checks=True)`, so
  a future view added on plain `APIView` fails this suite instead of passing it silently.
  (3) The `ENDPOINTS` matrix's completeness claim was a comment, not a test. Added
  `test_every_org_scoped_route_has_an_endpoints_matrix_entry`, which introspects
  `api.v1.orgs.urls.urlpatterns` for every `<slug:slug>`-bearing route and asserts each
  appears in `ENDPOINTS`; confirmed to fail by adding a throwaway routed endpoint (observed
  `AssertionError: routes with no ENDPOINTS entry: {'/api/v1/orgs/{slug}/throwaway-probe/'}`),
  then removed it. (4) `REST_FRAMEWORK` set no `DEFAULT_PERMISSION_CLASSES`, defaulting to
  `AllowAny` — a future view that forgets `permission_classes` would be open by default. Set
  the default to `IsAuthenticated`. Verified every view in the codebase already declares its
  own `permission_classes` (including `RoleListView`'s per-method `get_permissions` override),
  and that `drf-spectacular`'s schema/docs views set their own `AllowAny` via
  `SERVE_PERMISSIONS` independent of this default — so no view needed changing. Added a test
  asserting the default and a second constructing a bare `APIView` with no
  `permission_classes` to prove it is rejected. 13 new tests; backend suite is now 262.
  `scripts/test.sh` re-run clean, including the Playwright smoke test against
  `GET /api/v1/health/`, confirming the default-deny change did not touch that endpoint's
  explicit `AllowAny`.

- Task 15: Registration now places the registrant in an organization. The
  orchestration lives at the delivery layer, `api/v1/auth/registration.py`
  (`register_with_organization`), not in either domain: `domains/accounts` must
  never import `domains/organizations`, since "a new registrant gets an
  organization" is a product policy, not an identity rule, and
  `domains/organizations` already imports `domains/accounts` (for `hash_token`),
  so the reverse import would be a genuine cycle. `domains/organizations/services.py`
  gained three functions: `default_organization_name(email)` (`"ada's
  organization"`, editable later — asking for a name at registration is a
  conversion tax before the user knows the product), `pending_invitations(email,
  now)`, and `convert_pending_invitations(user, now)`, which converts every live
  invitation for the registering address into an `ACTIVE` `Membership` without
  requiring the emailed token — registering with the invited address already
  proves control of it, and the verification email that follows proves it again
  before the account is usable. `register_with_organization` converts pending
  invitations first and creates a new organization only if there were none, so an
  invited registrant never gets a stray organization of their own. The whole
  orchestration is one `transaction.atomic()` block: a user who exists without any
  organization cannot reach a single org-scoped endpoint, so a half-applied
  registration is worse than a failed one. Proven by deliberately removing the
  `@transaction.atomic` decorator and re-running the rollback test: the user row
  survived a forced organization-creation failure (`AssertionError: assert not
  True` on `User.objects.filter(email=...).exists()`), confirming the wrapper is
  load-bearing rather than decorative; restored afterward.
  Deviation from the brief, matching the Task 12/13 precedent: `domains/accounts.tests.conftest`
  fixtures/imports use `domains.accounts.models.User` rather than
  `django.contrib.auth.base_user.AbstractBaseUser` for typing, since django-stubs
  resolves `Membership.user` to the concrete `User` regardless of annotation.
  The API test file's `T0` is derived from `dt.datetime.now(dt.UTC)` rather than a
  fixed historical instant, because the registration endpoint under test stamps
  the resulting membership with the real `timezone.now()` — a fixed `T0` far in the
  past would make the invitation appear expired by the time the HTTP call runs.
  No behavioural change in either case. Also added one test beyond the brief:
  `test_a_failure_creating_the_organization_rolls_back_the_new_user`, which
  monkeypatches `create_organization` to raise and asserts no user row survives —
  the brief's own test list did not include an atomicity proof. Backend suite is
  now 276 tests (262 plus 14 — 7 conversion, 7 registration including the
  atomicity test). See `.superpowers/sdd/task-15-report.md`.

- Task 15 review fixes: (1) `register_with_organization`'s outer `transaction.atomic()`
  wrapped `register_user`, which calls `send_email.send()` synchronously — with the
  real `QueuedEmailSender` that is an immediate `task.delay()` broker publish, not
  something Django defers on commit by itself. A rolled-back registration (organization
  creation failing after the user was created) could therefore already have queued —
  or a worker already have run — a "confirm your email" task for a user the rollback
  was about to delete. Fixed by wrapping the injected `EmailSender` in a small
  `_DeferUntilCommitEmailSender` defined in `api/v1/auth/registration.py` (the delivery
  layer that owns the atomic block, not the domain) whose `send()` registers
  `transaction.on_commit(...)` instead of calling straight through; the callback is
  discarded on rollback and fires only after a real commit. Proven with
  `test_a_failure_creating_the_organization_queues_no_verification_email`, confirmed to
  fail (email queued despite rollback) before the fix and pass after. Fixing this
  surfaced that two existing tests
  (`test_register_queues_the_verification_email`, `test_verification_activates_the_account`
  in `api/v1/auth/tests/test_auth_endpoints.py`) relied on the send happening inline
  within the test's own wrapping transaction, which never commits under
  `pytest.mark.django_db`; both now use pytest-django's
  `django_capture_on_commit_callbacks(execute=True)` to run the deferred callback
  without a real commit — no assertion in either test was weakened.
  (2) `convert_pending_invitations` read `Invitation` rows with a plain `.filter()`
  before mutating them, the one path in `domains/organizations/services.py` left
  without the `select_for_update()` discipline `accept_invitation`, the invite-supersede
  path, and the last-owner rule all already use — a concurrent `invite_member` supersede
  racing an in-flight conversion for the same address was an unlocked TOCTOU gap of the
  same shape fixed three times already. Added `_locked_pending_invitations`, the same
  query locked with `select_for_update()`, and pointed `convert_pending_invitations` at
  it instead of the (still separately available, still deliberately unlocked, now
  documented as read-only) `pending_invitations` helper. Proven with
  `test_convert_pending_invitations_locks_the_rows_for_update`, a `CaptureQueriesContext`
  assertion mirroring `test_accept_invitation_locks_the_row_for_update`, confirmed to
  fail without the lock.
  (3) Documented, rather than changed, the accepted risk of converting invitations at
  registration time (spec §5): registering with an invited address consumes that
  invitation before anyone has proven control of the inbox, so an attacker who knows or
  guesses an invited address can register with it first and attach its membership to an
  account with a password of their choosing. Login stays gated behind email
  verification, so there is no early *usable* access — but the invitation is already
  consumed, and a real owner who later clicks the unsolicited verification link
  activates the attacker's account. Recorded as a known, accepted Phase 2 decision and
  explicit Phase 5 security-review item in `AGENTS.md`'s Authorization section,
  alongside the existing Phase 1 health-endpoint exception, with a pointer comment at
  the `convert_pending_invitations` call site in `api/v1/auth/registration.py`. No code
  behaviour changed for this item.
  Backend suite is now 278 tests (276 plus 2 — the email-deferral proof and the
  conversion-lock proof). Full gate (`bash scripts/test.sh`) re-run clean. See
  `.superpowers/sdd/task-15-report.md`, "Fix: review findings," for full detail.

- Task 15a: Extended `GET /api/v1/auth/me/` to carry organization context, so
  Part C's frontend (`AuthProvider`, `usePermission`, the organization switcher)
  has a single endpoint to hydrate from. `user_payload` (`api/v1/auth/serializers.py`)
  gained `organization` and `permissions` keyword parameters and now returns
  `{"id", "email", "is_verified", "date_joined", "memberships": [...],
  "active_organization": {...} | null, "permissions": [...]}`. `memberships` lists
  only `ACTIVE` memberships (ordered by organization name) — an `INVITED` row is
  not membership, mirroring `is_active_member`/`resolve_permissions`, and does not
  appear, is not selectable as the active organization, and contributes no
  permissions. `MeView` takes `?organization=<slug>` as a *query parameter*, not a
  path segment, because `/auth/me/` is the session itself, not an org-scoped
  resource (spec Amendments 2 and 3) — the switcher rescopes `permissions` without
  a second endpoint. Omitting it falls back to the caller's first ACTIVE
  membership (alphabetical by organization name). Requesting an organization the
  caller does not belong to is a 404, byte-identical to a non-existent slug,
  matching `HasOrgPermission` (Task 14) — a 403 would confirm the organization
  exists. A user with no ACTIVE membership gets `memberships: []`,
  `active_organization: null`, `permissions: []`, not an error. The returned
  `permissions` list is documented in `user_payload`'s docstring as a UX
  convenience only: every org-scoped endpoint independently re-derives
  permissions through `HasOrgPermission`, so nothing is trusted because it
  appeared in this payload — the one place a generated product's frontend is
  most likely to cross that line. The org lookup (`_active_membership` in
  `api/v1/auth/views.py`) lives in `api/`, not in `domains/accounts` — identity
  still knows nothing about tenancy, confirmed by
  `backend/tests/test_architecture.py` continuing to pass unchanged.
  Confirmed the INVITED-exclusion test is load-bearing, not passing for the wrong
  reason: temporarily broadened the `memberships` queryset in `user_payload` to
  include `Membership.Status.INVITED` alongside `ACTIVE`, re-ran
  `test_an_invited_membership_is_not_active`, and observed it fail
  (`AssertionError: an unaccepted invitation is not membership`, with the invited
  Acme membership present in the body) before reverting the change. Backend suite
  is now 284 tests (278 plus 6 new — one per scenario in the brief: active
  memberships listed, permissions resolved for an Owner, `?organization=` rescoping
  between two orgs, a foreign slug returning 404, no-membership nulls, and the
  INVITED-exclusion proof). Full gate (`bash scripts/test.sh`) re-run clean. See
  `.superpowers/sdd/task-15a-report.md`.

- Task 15a review fixes: (1) consolidated the hand-rolled `status=ACTIVE`
  membership query, duplicated across `user_payload`, `_active_membership`, and
  `OrganizationListCreateView.get`, into two domain functions in
  `domains/organizations/services.py` — `active_memberships(*, user)` (every
  ACTIVE membership, ordered) and `active_membership(*, user, slug=None)` (one
  membership, or the default). `domains.access.is_active_member` (Task 14) is
  unchanged and still owns the boolean predicate that composes with permission
  resolution; the delivery layer's three query sites now read through
  `organizations.services` instead of building their own querysets.
  `grep -rn "Status.ACTIVE" backend/api/ --include=*.py | grep -v tests` now
  returns nothing. (2) Both domain functions order by
  `organization__name, organization__slug` rather than name alone — `name` is a
  non-unique `CharField`, so a name-only tiebreak leaves `.first()` (the default
  active organization) and the `memberships` list order to the database's
  whim for two organizations sharing a name. Added
  `test_the_default_active_organization_is_stable_across_same_named_organizations`
  (two organizations both named "Acme", distinct slugs), asserting the active
  organization and memberships order are identical across five repeated
  `/auth/me/` calls. Verified the fix addresses a real gap (not just a test
  that happens to pass either way): temporarily reverted the ordering to
  `organization__name` alone and inspected the generated SQL directly
  (`str(queryset.query)`), confirming the `ORDER BY` clause carried no
  tiebreaker at all in that state; the repeated-call test still passed even
  then, because two rows read back-to-back in one process without concurrent
  writes happen to come back in heap-insertion order on this Postgres — which
  is exactly the danger the finding describes: a name-only ordering can pass
  by accident until a query plan or physical layout changes. Restored the
  slug tiebreaker and re-confirmed the `ORDER BY` clause includes it. (3)
  Removed the dead `UserSerializer` from `api/v1/auth/serializers.py` — grepped
  the whole backend first and confirmed zero references outside DRF's own
  source and its own now-deleted definition. (4) Replaced `Any` with concrete
  types: `_active_membership`'s `user` parameter is now `User`, its return is
  `Membership | None`; `user_payload`'s `organization` parameter is now
  `Organization | None`. Retyping surfaced one further `Any`-shaped gap:
  `RegistrationResult.user` (`api/v1/auth/registration.py`) was typed
  `AbstractBaseUser`, which `mypy` rejected once `user_payload` demanded the
  concrete `User` — retyped to `User` per AGENTS.md's "user-model split" note,
  since `register_user` already returns the concrete type. Backend suite is now
  285 tests (284 plus 1, the determinism proof above). Full gate
  (`bash scripts/test.sh`) re-run clean; `lint-imports` still 2 kept, 0 broken,
  zero `ignore_imports` exemptions. See `.superpowers/sdd/task-15a-report.md`,
  "Fix: review findings," for full detail.

- Task 16: Added `frontend/src/api/client.ts`, the single fetch-based API client
  every future React component uses to talk to the backend. `apiRequest<T>` (plus
  `api.get/post/patch/del` convenience wrappers) sends `credentials: "include"` on
  every request so the httpOnly `access`/`refresh` cookies travel, attaches the
  readable `csrftoken` cookie as `X-CSRFToken` on unsafe methods only, and
  bootstraps that cookie via `GET /api/v1/auth/csrf/` when it is absent (a cold
  browser's first POST). A 401 triggers exactly one `POST /api/v1/auth/refresh/`
  followed by a single replay of the original request; concurrent 401s share one
  in-flight refresh promise (`refreshInFlight`) rather than each firing their own —
  load-bearing because Task 7 enabled `ROTATE_REFRESH_TOKENS`/
  `BLACKLIST_AFTER_ROTATION`, so N independent refreshes would have the first
  rotation blacklist the token the other N-1 present and log the user out. A
  `sessionEnded` latch (cleared by `resetAuthState`) stops a failed refresh from
  being retried on every subsequent request, and `onAuthLost` lets Task 17's
  `AuthProvider` subscribe to "the refresh failed, you are logged out." The
  `{"error": {"code", "message", "details"}}` envelope is parsed into a typed
  `ApiError` (`status`, `code`, `details`); a non-envelope body (Django's CSRF
  403 is plain text) degrades gracefully instead of throwing a `SyntaxError` from
  `response.json()`.
  Two of the brief's own test scenarios ("refreshes once and replays" and "does
  not loop when the refresh itself fails") needed a `csrftoken` cookie seeded up
  front: `RefreshView` is itself a `CsrfProtectedAPIView` (confirmed in
  `backend/api/v1/auth/views.py`), so the client's internal refresh POST also runs
  through the CSRF-bootstrap path, and with no pre-existing cookie that inserts an
  extra fetch call the brief's mocked response sequences did not account for. A
  real session reaching a 401 already has the cookie from an earlier action, so
  the fix was to the tests' preconditions, not the client code, which matches the
  brief verbatim. Two tests were added beyond the brief's seven: the CSRF cold-
  bootstrap path before an unsafe request, and the non-envelope 403 body. The
  coalescing test was confirmed load-bearing by temporarily removing the shared
  in-flight promise: three concurrent 401s then produced three refresh calls (not
  one), the test failed exactly as intended, and the fix was reverted. See
  `.superpowers/sdd/task-16-report.md`. Frontend suite is 16 tests (7 existing plus
  9 new). No dependency was added; no `any` introduced; TypeScript stays `^6.0.2`.

- Task 17: Added `frontend/src/auth/` — `AuthProvider` (hydrates `GET
  /api/v1/auth/me/` on mount and exposes `status`, `user`, `memberships`,
  `activeOrganization`, `permissions`, `login`, `logout`, `register`,
  `selectOrganization`, `reload`), `<ProtectedRoute>`, and `usePermission`.
  Added `react-router` (`^8.2.0`) — the frontend's first router; the resolved
  `8.2.0` had already cleared pnpm's `minimumReleaseAge` quarantine, so no
  `minimumReleaseAgeExclude` entry was needed in `frontend/pnpm-workspace.yaml`.
  Both `usePermission` and `<ProtectedRoute>` carry an explicit comment that
  they are UX affordances only, never the security control — the backend
  independently re-derives permissions on every org-scoped request through
  `HasOrgPermission` (Task 14) and returns 403/404 regardless of what the
  frontend believes. `<ProtectedRoute>` renders a loading placeholder (not a
  redirect) while `status === 'loading'`, so a logged-in user is never bounced
  to `/login` mid-hydration on refresh; this is asserted by a dedicated test
  that checks no redirect occurred during the loading phase, not merely that
  authenticated/anonymous outcomes are correct. `selectOrganization` re-hydrates
  via `?organization=<slug>` rather than filtering a cached permission list —
  the backend is the authority on what an org's permissions are. `AuthProvider`
  subscribes to Task 16's `onAuthLost` in a `useEffect` that returns an
  unsubscribe, per Task 16's review note that listeners are not cleared by
  `resetAuthState`.
  Deviation from the brief (contract correction, not a style choice): the
  brief's `types.ts`, `AuthProvider.tsx`, and test fixtures assumed a nested
  `MeResponse` shape (`{user: {...}, ...}`, `active_organization` as a bare
  slug string, membership `role` as `{id, name}` with a `status` field) that
  predates Task 15a and does not match the real, already-shipped
  `GET /api/v1/auth/me/` contract. Confirmed by reading
  `backend/api/v1/auth/serializers.py::user_payload` directly: the actual
  payload is flat (`id`, `email`, `is_verified`, `date_joined` at the top
  level), `active_organization` is `{slug, name} | null`, and each membership
  is `{slug, name, role}` with `role` a plain string (the endpoint only lists
  ACTIVE memberships, so a `status` field would be meaningless). `types.ts`
  was written to match the serializer field-for-field, with a comment naming
  it as the source of truth, and the test fixtures use the real shape so the
  suite exercises the actual contract rather than a stale one. No part of the
  `AuthValue`/`usePermission`/`<ProtectedRoute>` API surface or behaviour
  changed. A second lint-driven deviation: the brief's mount effect called the
  shared `hydrate` helper directly, which `eslint-plugin-react-hooks`'s
  `set-state-in-effect` rule (v7) flags as calling setState from an effect
  body; the mount effect now performs the fetch and `setState` inline
  (matching the "subscribe to an external event, setState in a callback"
  pattern the rule expects), while `hydrate` remains available for
  `login`/`selectOrganization`/`reload`, which run outside effects. Added a
  `ProtectedRoute.test.tsx` beyond the brief's single `AuthProvider.test.tsx`
  (which does not exercise `<ProtectedRoute>` at all), covering the
  loading/anonymous/authenticated cases with `MemoryRouter`, and two
  `AuthProvider` tests beyond the brief's four — org-switch re-hydration and
  `onAuthLost` clearing the session — since the brief's own fixture list
  omitted both despite the task's test-rigour requirements naming them.
  Frontend suite is now 25 tests (16 existing plus 9 new: 6 in
  `AuthProvider.test.tsx`, 3 in `ProtectedRoute.test.tsx`). See
  `.superpowers/sdd/task-17-report.md`.

- Task 18: Added the five auth screens (`frontend/src/pages/auth/`) —
  `LoginPage`, `RegisterPage`, `VerifyEmailPage`, `ForgotPasswordPage`,
  `ResetPasswordPage` — plus `HomePage` (the Phase 1 health panel, now behind
  auth, showing the signed-in user's email and a sign-out button), and wired
  all six into `react-router` at `/login`, `/register`, `/verify`,
  `/forgot-password`, `/reset-password`, and `/` (the last gated by Task 17's
  `<ProtectedRoute>`). `AuthProvider` is now mounted in `main.tsx`, wrapping
  `App`. These are unstyled placeholders — no CSS framework, no component
  library — but every input has a `<label htmlFor>`, every error is
  associated via `aria-describedby`, form-level errors live in a
  `role="alert"` region, and every submit button disables while its request
  is in flight. `forgot-password` and the account-unverified resend both show
  the identical message regardless of whether the address exists, matching
  the backend's account-enumeration-safe 204. Added
  `@testing-library/user-event` (`^14.6.1`) as a devDependency to drive real
  typing/click interaction in tests; it had already cleared pnpm's
  `minimumReleaseAge` quarantine, so no `pnpm-workspace.yaml` change was
  needed. `vite.config.ts` gained an explicit `appType: 'spa'` so a hard
  refresh of a client-routed path (e.g. `/login`) is served `index.html`
  instead of 404ing.
  Deviation from the brief (contract correction, caught before coding, per
  the coordinator's explicit direction): the brief's `RegisterPage` included
  a required "Organization name" field wired to `register(email, password,
  organizationName)`, sent to the backend as `organization_name`. The real
  `RegisterSerializer` (`backend/api/v1/auth/serializers.py`) accepts only
  `email` and `password` — there is no `organization_name` field, and
  `domains/organizations/services.py::default_organization_name` documents
  this as deliberate product policy (asking for an org name before the user
  knows the product is a conversion tax; the name is derived from the email
  address and is renamed later in org settings). The brief's version would
  have shipped a required-looking field whose value the backend silently
  discards — a lying form. Removed the field from `RegisterPage`, replaced
  its copy with an honest one-liner about the automatic name, and corrected
  Task 17's `AuthProvider.register` signature from `(email, password,
  organizationName)` to `(email, password)` — a signature built against the
  same stale contract, fixed here rather than left in place, since Task 17
  had not shipped a test exercising `register()` directly to protect it.
  While already editing `AuthProvider.tsx`, extracted the mount effect's and
  `hydrate`'s duplicated success/failure session-mapping into a single pure
  `applyMeResult` helper both now call (Task 17's review note; not otherwise
  in scope for Task 18).
  Two further contract corrections, same root cause: the brief's
  `ResetPasswordPage` posted `{token, password}`, but
  `ResetPasswordSerializer` names that field `new_password` — fixed to match.
  The brief's `VerifyEmailPage` set state synchronously inside a `useEffect`
  for the missing-token case, which `eslint-plugin-react-hooks`'s
  `set-state-in-effect` rule rejects; restructured so the missing-token state
  is derived directly at render (a fact about the URL, not an effect
  outcome), leaving the effect to handle only the actual network request.
  Also fixed a real bug caught by the test suite, not the brief: `handleSubmit`
  in `ForgotPasswordPage`'s original code used `try/finally` with no `catch`,
  so a rejected `api.post` (the always-204 endpoint failing at the network
  level) surfaced as an unhandled promise rejection instead of being silently
  absorbed as the neutral-outcome design requires; added the `catch`.
  Test rigour beyond the brief's single `LoginPage.test.tsx`: added
  `RegisterPage.test.tsx` (no organization field present; posts only email
  and password; shows the `email_already_registered` error),
  `VerifyEmailPage.test.tsx` (posts the token from `?token=`, success,
  invalid-token error, missing-token case), `ForgotPasswordPage.test.tsx`
  (asserts the identical neutral message for both a normal post and a
  network-level failure — not just "known vs. unknown address," since the
  backend never actually reveals that distinction to the client), and
  `ResetPasswordPage.test.tsx` (missing token, correct `new_password` field
  name on submit, invalid-token error).
  The existing Playwright smoke test (`frontend/e2e/health.spec.ts`) asserted
  on the health panel at `/`, which is now behind `<ProtectedRoute>` — an
  anonymous browser is redirected to `/login` before ever seeing it. Building
  the authenticated version of that smoke test (a real register → verify →
  login flow against the live backend) is Task 21's job, which owns the full
  e2e auth flow. Rewrote the test, in scope for this task only, to assert
  what Task 18 actually changed: an anonymous visit to `/` redirects to
  `/login` and the login screen it lands on is real (labelled inputs
  present), not that authenticated health data renders.
  Frontend suite is now 41 tests across 10 files (25 carried over from Task
  16/17 unchanged, plus 16 new: 4 `LoginPage`, 3 `RegisterPage`, 3
  `VerifyEmailPage`, 2 `ForgotPasswordPage`, 3 `ResetPasswordPage`, and
  `App.test.tsx`'s existing 4 cases reframed onto `HomePage` with one added
  `signed-in-as` assertion). See `.superpowers/sdd/task-18-report.md`.

- Task 19: Added `frontend/src/pages/orgs/` — `OrganizationSwitcher`,
  `MemberListPage`, `RoleEditorPage` — and `frontend/src/api/orgs.ts`
  (`listMembers`, `inviteMember`, `removeMember`, `assignRole`, `listRoles`,
  `createRole`, `setRolePermissions`, `fetchPermissionCatalogue`), mounted at
  `/orgs`, `/orgs/:slug/members`, `/orgs/:slug/roles`. Every gated control
  (`usePermission('org.members.invite')`, `'org.roles.manage'`,
  `'org.members.remove'`) carries the same comment as Task 17/18: this is a
  UX affordance, never the security control — `HasOrgPermission` (Task 14)
  independently re-derives and enforces every one of these on the backend.
  Role assignment is gated on `org.roles.manage`, not a members-specific
  permission, matching `MemberRoleView`'s own reasoning (deciding what a role
  means and deciding who holds it are the same power). System roles
  (`is_system: true`) disable every permission checkbox and the save button
  in the role editor, so the UI never offers an action the backend would
  reject with `SystemRoleImmutable`. After invite / role assignment / role
  save, the relevant list is re-fetched from the server rather than updated
  optimistically.
  Deviations from the brief (contract corrections, verified against
  `backend/api/v1/orgs/{urls,views,serializers}.py` before coding, per this
  task's explicit instruction that the brief's frontend contracts had been
  stale three times already in Tasks 17-18): (1) Member rows are keyed by
  `user_id`, not a separate membership `id` — `MemberSerializer` has no `id`
  field, and `MemberRemoveView`/`MemberRoleView` take `<int:user_id>` in the
  URL, not a membership id. `MemberRow.user_id` and every member-scoped call
  use that field throughout. (2) Assigning a role (`MemberRoleView.put`) and
  saving a role's permissions (`RoleDetailView.put`) are both HTTP PUT
  handlers with no `patch` method defined on either view — sending PATCH
  would 405. The client (`frontend/src/api/client.ts`) had no `put` method
  (`get`/`post`/`patch`/`del` only, from Task 16); added `api.put`, and
  `orgs.ts::assignRole`/`setRolePermissions` call it. (3) The permission
  catalogue (`PermissionCatalogueView`, via `PermissionSerializer`) returns
  `{"permissions": [{"permission": ..., "label": ...}]}`, not
  `{"code": ..., "description": ...}` as the brief assumed — `orgs.ts`'s
  `PermissionDescriptor` and the role editor's checkbox labels use
  `permission`/`label`. (4) `MeResponse`/`Membership` (Task 17's real,
  already-shipped shape) is flat with `active_organization` as
  `{slug, name} | null` and `membership.role` as a plain string — the
  brief's test fixtures and `OrganizationSwitcher` assumed the stale nested
  shape corrected in Task 17 (`{user: {...}}`, `role: {id, name}`,
  membership `status`). The switcher and both test files were written
  against the real, already-corrected contract instead.
  A lint-driven restructure, matching the Task 17/18 precedent: both pages'
  mount effects call a module-level fetch-only helper
  (`fetchMemberData`/`fetchRoleData`, no `setState` inside) and apply the
  result inline in the effect's `.then`/`.catch`, rather than calling a
  `useCallback`-wrapped loader that itself calls `setState` — the latter
  trips `eslint-plugin-react-hooks`'s `set-state-in-effect` rule. The same
  fetch-only helper is reused by a `refresh()` used after invite/assign/
  remove/save/create, which run from event handlers, not an effect, so no
  such rule applies there.
  `HomePage` gained a `/orgs` link (Task 18 had omitted it since the route
  didn't exist yet).
  Frontend suite is now 50 tests (41 carried over from Task 18 unchanged,
  plus 9 new: 5 `MemberListPage.test.tsx`, 4 `RoleEditorPage.test.tsx`). See
  `.superpowers/sdd/task-19-report.md`.

- Task 20: Added `website/src/pages/register.astro` and
  `website/src/pages/login.astro`, and linked both from
  `website/src/pages/index.astro`. Each page reads `import.meta.env.PUBLIC_APP_URL`
  (already defined in `.env.example` and already passed to the `website` service
  in `compose.yaml`, and already read by `index.astro` for its existing
  "Open the application" link) to build links into the React app's `/register`
  and `/login` routes — no new environment variable was introduced. `website/`
  still contains no authentication logic: these pages only link to the app,
  where the cookie/CSRF story lives; they do not post credentials or read
  session state. `pnpm check` reports 0 errors/warnings/hints; `pnpm build`
  produces three static pages (`/`, `/register`, `/login`); the built HTML for
  `/register` and `/login` contains the actual `PUBLIC_APP_URL` value, not a
  literal `undefined` or a silently-defaulted `localhost`. See
  `.superpowers/sdd/task-20-report.md`.

Phase 1's completed work is recorded in `sprint_history.md`.

## Work in progress

None.

## Blockers

None.

## Acceptance conditions

Phase 2's acceptance conditions, from the spec. None are certified yet — Task 21 closes
out the phase and verifies them from a clean state.

- [ ] A user can register, receive a verification email through the `EmailSender`
      interface, verify, and log in
- [ ] Registration creates an organization with the registrant as Owner
- [ ] `access` and `refresh` cookies are httpOnly; an unsafe request without
      `X-CSRFToken` is rejected
- [ ] A refresh rotates the token and blacklists the previous one; a replayed refresh
      token is rejected
- [ ] An org admin can create a custom role, assign catalogue permissions, and assign
      that role to a member
- [ ] An endpoint requiring a permission the caller lacks returns 403; an endpoint for
      an organization the caller does not belong to returns 404
- [ ] Removing the last active Owner of an organization is refused by the domain service
- [ ] Password reset requests return 204 for both known and unknown addresses
- [ ] Auth endpoints are rate limited
- [ ] The React app protects routes, renders permission-gated UI, and manages members
      and roles
- [ ] The import contract fails the build if a domain module imports a vendor SDK
- [ ] `.env.example` documents every new environment variable *and* it reaches the
      service that reads it
- [ ] `scripts/test.sh` passes in full, including the Playwright end-to-end flow

### Phase 1's acceptance conditions

Re-verified with the stack running from a clean state
(`docker compose down -v && docker compose up -d --build`) as part of Phase 1's Task 16:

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

`scripts/test.sh` (and `scripts/test.ps1`) pass against the seven-service stack. The
frontend suite is at 50 tests (41 plus 9 added in Task 19 — 5 in
`src/pages/orgs/MemberListPage.test.tsx`, 4 in
`src/pages/orgs/RoleEditorPage.test.tsx`). The 41 figure was 25 plus 16 added in
Task 18. The 25 figure was 16 plus 9 added in Task 17 — 6 in
`src/auth/AuthProvider.test.tsx`, 3 in `src/auth/ProtectedRoute.test.tsx`. The
backend suite is at 285 tests (284 plus 1 added fixing Task 15a's review findings — see
"Completed" above). The 284 figure was 278 plus 6 added in Task 15a.
The 278 figure was 276 plus 2 added fixing Task 15's review findings — the
email-not-queued-on-rollback proof in `api/v1/tests/test_registration_creates_org.py`
and the conversion-locks-for-update proof in
`domains/organizations/tests/test_conversion.py`). The 276 figure was 262 plus 14 added
in Task 15 — 7 conversion tests in
`domains/organizations/tests/test_conversion.py`, 7 registration tests in
`api/v1/tests/test_registration_creates_org.py` including the deliberate-break
atomicity proof). The 262 figure was 249 plus 13 added fixing Task 14's review findings — 4 for
`is_active_member`, 6 parametrised CSRF assertions over the unsafe org-scoped endpoints, 1
for `ENDPOINTS` matrix completeness, 2 for the default-deny permission posture). The 249
figure was 185 plus 64 added in Task 14 — 38 covering the
permission class and the 404-not-403 rule across every org-scoped endpoint, 26
covering the endpoint surface itself). The 185 figure was 182 plus 3 added fixing Task
13 review findings — a
reinvite-supersedes-the-earlier-token test, a case-insensitive acceptance test, and a
membership-upsert-race test). The 182 prior figure is 157 plus 25 added in Task 13 —
15 for invitations including the locking-read assertion, 10 for role CRUD and
system-role immutability.
Note that until Task 8 the suite had been running under
`config.settings.dev` rather than `config.settings.test` — Compose exports
`DJANGO_SETTINGS_MODULE`, and pytest-django ranks the environment above the
`DJANGO_SETTINGS_MODULE` ini key. `addopts = ["--ds=config.settings.test"]` now pins it,
and `integrations` was added to `testpaths`, where 13 tests had never run at all.

```bash
docker compose up -d
bash scripts/test.sh          # or: powershell -File scripts/test.ps1
```
