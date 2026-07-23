# Phase 2 — Identity and Access

**Status:** Approved, ready for implementation planning
**Date:** 2026-07-22
**Source PRD:** [docs/reusable-project-template.md](../../reusable-project-template.md) §4.1, §4.2, §4.3, §10 Phase 2
**Predecessor:** [Phase 1 — Project Foundation](2026-07-22-phase-1-project-foundation-design.md)

## Scope

Phase 1 delivered a walking skeleton. Phase 2 delivers the identity layer every generated
product needs before it can have a single real feature: authentication, organizations and
memberships, a database-backed role and permission system, backend-enforced authorization,
and the frontend surface that consumes it.

**In scope:** custom `User` model, registration, email verification, login/logout, password
change and reset, account activation/deactivation, organizations, memberships, invitations,
org-scoped custom roles and permissions, JWT-in-httpOnly-cookie session handling, CSRF
protection, rate limiting on auth endpoints, a minimal email provider boundary, the shared
API foundation (error envelope, pagination, OpenAPI), the React auth and org-management
shell, and Astro registration entry points.

**Explicitly out of scope:** social and OAuth login, multi-factor authentication, billing
and entitlements (Phase 3), email templating and user notification preferences (Phase 4),
audit logging, session-device management, and SCIM or directory sync. Each is either a
later phase or a product-specific concern.

Social login is excluded deliberately, not by omission. PRD §4.1 asks only for "future
extension to social or external authentication providers." The `domains/accounts`
authentication seam described below is what makes that extension cheap when a product
needs it.

## Decisions

| Decision | Choice | Rationale |
|---|---|---|
| Tenancy | Users + Organizations + Memberships | The common SaaS shape and the most painful thing to retrofit. Phase 3 billing attaches to the organization. |
| Auth transport | JWT in httpOnly cookies | Tokens unreadable by JS, so XSS cannot exfiltrate a session. Costs a mandatory CSRF story. |
| Token issuance location | Delivery layer, not domain | A product can swap to opaque sessions without touching a domain module. |
| RBAC model | Database-stored custom roles | Org admins create roles and assign permissions. More machinery than fixed roles, but products get a real role-management surface rather than a code change. |
| Permission vocabulary | Code-declared catalogue | Roles are rows; the permission strings they reference are declared in code and extended per product. |
| Org context | URL path segment | `/api/v1/orgs/<slug>/...` — explicit at every call site, visible in logs, impossible to forget. |
| Email in Phase 2 | Minimal sender interface | Verification and reset need mail now. The interface lands in Phase 2 with a console/SMTP adapter; Phase 4 swaps the adapter, not the flows. |
| Frontend depth | Auth + org management shell | Coherent, unstyled placeholders a product replaces. Not a design system. |
| Social/OAuth login | Out of scope | PRD asks only for future extensibility, which the domain seam provides. |

## Amendments (2026-07-22, post-approval)

Writing the implementation plan surfaced four points where the approved design
was wrong or underspecified. All four are resolved here; the sections below
already reflect them.

1. **`domains/organizations` imports `domains/access`, not the reverse only.**
   §1 claimed "`access` imports `organizations`; nothing but the delivery layer
   imports `access`." That is not achievable: seeding the Owner role requires
   every catalogue permission, and role CRUD must validate against the
   catalogue. Resolved by making `domains/access/catalogue.py` a **leaf module**
   that imports nothing from `domains/` — `organizations/services.py` imports the
   catalogue, and `access/services.py` imports `organizations/models.py`. No
   module-level cycle, but the dependency is mutual at package granularity.
   `domains/organizations` also imports `domains/accounts` for token hashing and
   the `EmailSender` protocol; that direction is one-way and stays that way.

2. **The session endpoint is `/api/v1/auth/me/`, not `/api/v1/me/`.** §7 named
   the latter. Everything else in the auth namespace is under `/auth/`, and
   splitting one endpoint out of it buys nothing.

3. **`/auth/me/` accepts `?organization=<slug>`.** The design specified org
   context as a URL path segment for org-scoped *resources* but never said how
   the switcher rescopes the session. `/auth/me/` is the session itself, not an
   org-scoped resource, so it takes the slug as a query parameter selecting
   which membership `permissions` resolves against. Requesting an organization
   the user does not belong to returns 404, consistent with §3.

4. **A CSRF bootstrap endpoint is required.** §4 assumed the frontend can read
   the `csrftoken` cookie, but Django only sets that cookie when a view requests
   the token. On a cold browser it is absent, so the first login POST would be
   rejected. `GET /api/v1/auth/csrf/` exists to mint it.

Additionally, `smtplib` and `django.core.mail` cannot go in the import-linter
contract as §1 implied — import-linter rejects subpackages of external packages
and does not cover stdlib. They are enforced by the AST test in
`backend/tests/test_architecture.py` instead, which is the same split Phase 1
used for `django.http`.

## 1. Backend architecture

### Domain decomposition

Three new domains, following the `domains/health` exemplar established in Phase 1: business
rules in services, infrastructure received as arguments, unit-tested with fakes.

| Domain | Responsibility | Services |
|---|---|---|
| `domains/accounts` | Who you are | `register_user`, `verify_email`, `authenticate`, `request_password_reset`, `reset_password`, `change_password`, `deactivate_user`, `reactivate_user` |
| `domains/organizations` | Where you belong, and what roles exist there | `create_organization`, `invite_member`, `accept_invitation`, `revoke_invitation`, `assign_role`, `create_role`, `set_role_permissions`, `delete_role`, `remove_member` |
| `domains/access` | What you may do | `resolve_permissions`, `has_permission`, and the permission catalogue |

`domains/access` is separate from `domains/organizations` so that the latter does not become
the grab-bag that "auth apps" typically become, and so Phase 3 billing extends one catalogue
rather than editing check sites.

`domains/access/catalogue.py` is a **leaf**: it imports nothing from `domains/`. That is what
keeps the dependencies acyclic — `organizations/services.py` imports the catalogue to seed
system roles and validate role permissions, while `access/services.py` imports
`organizations/models.py` to resolve a membership. `domains/organizations` additionally
imports `domains/accounts` for token hashing and the `EmailSender` protocol; `domains/accounts`
never imports `domains/organizations`, which is why registration's organization creation is
orchestrated at the delivery layer (Task 15). See Amendment 1.

### JWT is a delivery concern, not a domain concern

`domains/accounts.authenticate(email, password)` verifies credentials and returns a user or
raises. It knows nothing about tokens, cookies, or headers.

Token issuance, rotation, blacklisting, and cookie-setting live in `api/v1/auth/`, backed by
`djangorestframework-simplejwt`. The domain is unaware of the session representation, which
is what makes swapping it a delivery-layer change.

### The email provider boundary

Per the provider-boundary rule in `AGENTS.md`, the interface is defined by the domain and the
implementation by infrastructure:

- `domains/accounts/ports.py` declares an `EmailSender` protocol (`send(to, subject, body)`).
- `integrations/email/console.py` and `integrations/email/smtp.py` implement it.
- Wiring happens in the Celery task and the delivery layer, never inside a domain service.

Phase 4 replaces the adapter and adds templating and preferences without touching identity
flows.

### Enforcing the provider boundary in CI

`sprint_history.md` records that the provider-boundary rule is documented but not
automatically enforced — "a green suite is not proof of compliance." Phase 2 closes that gap
while the first real providers are being added.

The import-linter `forbidden` contract in `backend/pyproject.toml` is extended so
`domains/**` cannot import `jwt`, `rest_framework_simplejwt`, `smtplib`, or
`django.core.mail`. Where import-linter cannot express a rule (subpackages of external
packages), the existing AST-based test in `backend/tests/test_architecture.py` is extended
instead, following the precedent set for `django.http`.

Phase 3 then inherits a contract that already bites, before Paystack arrives.

## 2. Data model

```text
User                        email (unique, identifier), is_active, is_staff,
                            email_verified_at, date_joined
Organization                name, slug (unique), created_at
Membership                  user, organization, role, status(invited|active), joined_at
                            unique(user, organization)
Role                        organization, name, is_system, description
                            unique(organization, name)
RolePermission              role, permission (string from the catalogue)
                            unique(role, permission)
Invitation                  organization, email, role, token_hash, expires_at,
                            accepted_at, invited_by
EmailVerificationToken      user, token_hash, expires_at, used_at
PasswordResetToken          user, token_hash, expires_at, used_at
```

`User` is a custom model (`AUTH_USER_MODEL`) using email as the identifier, with no username
field. Substituting the user model after the first migration is one of the hardest things to
undo in Django, so it happens here, in the phase that introduces users.

### Token storage

Verification, reset, and invitation tokens are stored **hashed**, never in plaintext. A
database read must not yield live reset links. All are single-use, enforced by `used_at` or
`accepted_at`, and expire.

### System roles

Creating an organization seeds three system roles:

- **Owner** — holds every permission in the catalogue. Not editable, not deletable.
- **Admin** — org and member management, no ownership transfer.
- **Member** — read access to org resources.

Custom roles are org-scoped rows created on top of these. An organization must always retain
at least one active Owner; this is enforced in the domain service, so it holds regardless of
whether removal is triggered by an API call, the Django admin, or a management command.

### Permission catalogue

A code-declared vocabulary in `domains/access`, seeding at minimum:

```text
org.view            org.manage          org.delete
org.members.view    org.members.invite  org.members.remove
org.roles.view      org.roles.manage
```

Products extend the catalogue. Phase 3 adds `billing.*` to the same structure.

## 3. Authorization enforcement

Org-scoped endpoints carry the organization in the URL: `/api/v1/orgs/<slug>/members/`,
not an `X-Organization` header.

A DRF permission class, `HasOrgPermission("org.members.invite")`, resolves the slug to the
requesting user's membership, calls `domains.access.resolve_permissions`, and denies
otherwise. The permission class is a thin adapter: it makes no decisions. Every permission
check is therefore testable without an HTTP request.

**A request for an organization the user is not a member of returns 404, not 403.** A 403
confirms the organization exists, which leaks org slugs to anyone who can guess them.

## 4. Session mechanics

### Cookies

Two cookies, both `httpOnly`, `Secure` in production, `SameSite=Lax`:

| Cookie | Lifetime | Path |
|---|---|---|
| `access` | ~15 minutes | `/` |
| `refresh` | ~14 days | scoped to the refresh endpoint |

Because both are `httpOnly`, JavaScript cannot attach an `Authorization` header, so **CSRF
protection is mandatory**: Django's CSRF middleware with double-submit, the frontend reading
the readable `csrftoken` cookie and sending `X-CSRFToken` on unsafe methods.

Refresh tokens **rotate on use, and the previous token is blacklisted**. This provides real
revocation — logout terminates the session server-side, and a replayed stolen refresh token
is detectable rather than silently valid.

### Deployment constraint

`SameSite=Lax` requires the app and the API to be **same-site** in production, for example
`app.example.com` and `api.example.com`. Hosting them on different registrable domains
forces `SameSite=None; Secure`, which materially weakens the CSRF story.

Development is unaffected: `localhost:5173` and `localhost:8000` differ only by port, and
SameSite does not consider ports.

This constraint is documented in `.env.example` and the deployment notes rather than left to
be discovered during a production rollout.

## 5. Flows

| Flow | Behaviour |
|---|---|
| Register | User created inactive and unverified. An organization is created with the registrant as Owner. Verification email queued via Celery. |
| Verify email | Token consumed, `email_verified_at` set, account activated. |
| Login | `domains.accounts.authenticate`. An unverified email is rejected with a distinct error that does not confirm whether the address is registered. |
| Logout | Refresh token blacklisted, both cookies cleared. |
| Password reset request | Always returns 204, whether or not the address exists. The only difference is whether mail is sent. |
| Password reset | Single-use token, expires, invalidates existing sessions. |
| Invite member | An existing user receives a membership in `invited` status. An unknown email receives an `Invitation` that converts to a membership on registration. |

### Abuse controls

DRF throttles on login, registration, password-reset request, and verification, keyed on IP
and email. Without them the reset endpoint is a free email cannon and login is an unmetered
password oracle.

Failed logins are logged with enough context to alert on — never with the attempted password.

## 6. API foundation

Phase 2 introduces the first substantial API surface, so it also establishes what PRD §4.3
requires, once, for every later phase to inherit:

- A consistent error envelope via a DRF exception handler.
- Default pagination on list endpoints.
- OpenAPI schema generation via `drf-spectacular`.

Kept minimal. The point is that Phases 3 and 4 extend a shape rather than invent their own.

## 7. Frontend

### API client

An `apiClient` wrapper handles three concerns so that no component has to:

1. Sends `credentials: "include"` on every request.
2. Attaches `X-CSRFToken` on unsafe methods.
3. On a 401, attempts a single refresh and replays the original request. Concurrent 401s
   share one in-flight refresh rather than stampeding the refresh endpoint.

### Auth context and route protection

`AuthProvider` holds the current user, memberships, active organization, and resolved
permissions, hydrated from `GET /api/v1/auth/me/` on boot, and re-hydrated with
`?organization=<slug>` when the switcher changes scope (Amendments 2 and 3). `<ProtectedRoute>` gates routes;
`usePermission("org.members.invite")` gates rendering.

**Both are UX affordances only.** The permission list the frontend renders is the same list
the backend independently re-derives on every request. The frontend copy hides buttons; it
is never the security control. This is stated in a comment at the hook's definition, because
it is the line a generated product is most likely to cross.

### Screens

Login, register, verify, forgot password, reset password, organization switcher, member list
with invite and role assignment, and a role editor rendering the permission catalogue as
checkboxes. Coherent and unstyled — placeholders a product replaces.

The Astro site gains register and login entry points that link into the app. No
authentication logic lives in `website/`.

## 8. Testing

Following the Phase 1 pattern: business logic is tested through `domains/` with fakes, not
through the API.

- **Domain unit tests** with a fake `EmailSender` and an injected clock, so token expiry is
  tested by advancing the clock rather than sleeping. This is where business rules are
  proven: last-owner removal, single-use tokens, permission resolution, invitation
  conversion.
- **API tests** for the mechanics the domain cannot see: httpOnly and SameSite flags set,
  refresh rotation, blacklisted refresh rejected, CSRF rejection on a missing header, 404
  rather than 403 for a foreign organization, throttle enforcement.
- **Architecture tests** extended with the vendor-SDK contract from §1.
- **Vitest** for the API client's refresh-and-retry behaviour, concurrent-401 coalescing, and
  the permission hook.
- **Playwright** end to end against the running stack: register → verify → login → reach a
  protected page → invite a member → logout.

## Acceptance conditions

- [ ] A user can register, receive a verification email through the `EmailSender` interface,
      verify, and log in.
- [ ] Registration creates an organization with the registrant as Owner.
- [ ] `access` and `refresh` cookies are set `httpOnly`; a request without `X-CSRFToken` on
      an unsafe method is rejected.
- [ ] A refresh rotates the token and blacklists the previous one; a replayed refresh token
      is rejected.
- [ ] An org admin can create a custom role, assign permissions from the catalogue, and
      assign that role to a member.
- [ ] An endpoint requiring a permission the caller lacks returns 403; an endpoint for an
      organization the caller does not belong to returns 404.
- [ ] Removing the last active Owner of an organization is refused by the domain service.
- [ ] Password reset requests return 204 for both known and unknown addresses.
- [ ] Auth endpoints are rate limited.
- [ ] The React app protects routes, renders permission-gated UI, and manages members and
      roles.
- [ ] The import contract fails the build if a domain module imports a vendor SDK.
- [ ] `.env.example` documents every new environment variable.
- [ ] `scripts/test.sh` passes in full, including the Playwright end-to-end flow.
