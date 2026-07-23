# Phase 2 — Identity and Access Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver authentication, organizations with database-stored org-scoped roles, backend-enforced authorization, and the React auth and org-management shell.

**Architecture:** Three new domains — `domains/accounts` (identity), `domains/organizations` (membership and roles), `domains/access` (permission catalogue and resolution) — each holding business rules and receiving infrastructure by injection, following the `domains/health` exemplar from Phase 1. JWT issuance, cookie handling, and CSRF live entirely in the delivery layer (`api/v1/`), so the session representation can be swapped without touching a domain. Email sending sits behind an `EmailSender` protocol the domain declares and `integrations/email/` implements.

**Tech Stack:** Django 5.2 LTS, Django REST Framework, djangorestframework-simplejwt, drf-spectacular, Celery, PostgreSQL, pytest, ruff, mypy, import-linter, React 19, TypeScript, Vitest, Playwright, Astro.

**Spec:** [2026-07-22-phase-2-identity-and-access-design.md](../specs/2026-07-22-phase-2-identity-and-access-design.md)

## Global Constraints

Every task's requirements implicitly include this section.

### The `AUTH_USER_MODEL` one-way door — read before Task 1

Phase 1 already ran `migrate` against a database using Django's default
`auth.User`. Django **cannot** swap `AUTH_USER_MODEL` on a database that has
already migrated with a different user model — it fails with
`InconsistentMigrationHistory` or leaves unresolvable foreign keys.

This template has no production data, so the resolution is to destroy the
volume. **Task 1 requires `docker compose down -v`.** Anyone with local data
they care about must export it first. Every later task assumes the stack was
rebuilt from empty.

Do not attempt a data migration. Do not try to keep the existing volume.

### Pinned versions

Verified against PyPI on 2026-07-22. Use these exact values; do not substitute
"latest".

| Component | Pin | Notes |
|---|---|---|
| djangorestframework-simplejwt | `>=5.5,<5.6` | 5.5.1 declares support for Django 5.2 and Python 3.13. Brings `pyjwt>=1.7.1` transitively — do not pin PyJWT separately. |
| drf-spectacular | `>=0.30,<0.31` | OpenAPI schema generation. |

| react-router | `^8.2.0` | Verified with `npm view react-router version` on 2026-07-22. Phase 1 shipped no router at all. Use `react-router`, not `react-router-dom` — that split was retired in v7. Added in Task 17. |
| @testing-library/user-event | current | Added in Task 18. The existing suite has `@testing-library/react` and `/dom` only, which cannot drive form interactions. Verify the version at install time rather than pinning from memory. |

Both frontend additions may be blocked by pnpm's `minimumReleaseAge` quarantine
in `frontend/pnpm-workspace.yaml`. If so, add a narrow, dated
`minimumReleaseAgeExclude` entry with a documented reason — do **not** disable
the protection, which exists for every product generated from this template
(`AGENTS.md`).

**Rejected:** `django-ratelimit`. DRF ships throttling; a second rate-limiting
mechanism is redundant. Task 8 uses `rest_framework.throttling`.

### Rules that apply to every task

- `domains/**` must not import `api`, `tasks`, `integrations`, `rest_framework`,
  Django's request layer, or any vendor SDK. Task 9 makes the vendor-SDK half of
  that executable; until then, honour it manually.
- Business rules go in domain services. A view or serializer containing an `if`
  that expresses a business decision is a defect, not a shortcut.
- Every new environment variable is documented in `.env.example` in the same
  task that introduces it.
- Tokens are stored hashed, never in plaintext.
- Run the full gate before marking a task done:
  `docker compose up -d && bash scripts/test.sh`

---

## File Structure

### Created

| Path | Responsibility |
|---|---|
| `backend/domains/accounts/apps.py` | Django app config, label `accounts` |
| `backend/domains/accounts/models.py` | `User`, `UserManager`, `EmailVerificationToken`, `PasswordResetToken` |
| `backend/domains/accounts/ports.py` | `EmailSender` and `Clock` protocols the domain declares |
| `backend/domains/accounts/errors.py` | Domain exceptions raised by services |
| `backend/domains/accounts/tokens.py` | Token generation, hashing, and consumption |
| `backend/domains/accounts/services.py` | Registration, verification, authentication, password flows |
| `backend/domains/accounts/tests/` | Unit tests with fakes |
| `backend/domains/organizations/apps.py` | Django app config, label `organizations` |
| `backend/domains/organizations/models.py` | `Organization`, `Membership`, `Role`, `RolePermission`, `Invitation` |
| `backend/domains/organizations/errors.py` | Domain exceptions |
| `backend/domains/organizations/services.py` | Org creation, membership, invitation, role management |
| `backend/domains/organizations/tests/` | Unit tests |
| `backend/domains/access/catalogue.py` | The code-declared permission vocabulary |
| `backend/domains/access/services.py` | `resolve_permissions`, `has_permission` |
| `backend/domains/access/tests/` | Unit tests |
| `backend/integrations/email/console.py` | `EmailSender` writing to the log |
| `backend/integrations/email/smtp.py` | `EmailSender` over Django's mail backend |
| `backend/tasks/email.py` | Celery task that sends via the configured adapter |
| `backend/api/v1/auth/` | Login, logout, refresh, register, verify, reset endpoints |
| `backend/api/v1/orgs/` | Org-scoped member and role endpoints |
| `backend/api/v1/authentication.py` | `CookieJWTAuthentication` |
| `backend/api/v1/permissions.py` | `HasOrgPermission` |
| `backend/api/v1/throttling.py` | Email-plus-IP throttles for auth endpoints |
| `backend/api/v1/errors.py` | The shared error envelope exception handler |
| `backend/api/v1/auth/csrf.py` | `GET /api/v1/auth/csrf/` — mints the readable `csrftoken` cookie |
| `backend/integrations/email/queued.py` | `EmailSender` that hands off to the Celery task |
| `frontend/src/api/client.ts` | CSRF, credentials, refresh-and-retry |
| `frontend/src/auth/AuthProvider.tsx` | Current user, memberships, active org, permissions |
| `frontend/src/auth/ProtectedRoute.tsx` | Route gating |
| `frontend/src/auth/usePermission.ts` | Render gating |
| `frontend/src/pages/auth/` | Login, register, verify, forgot, reset screens |
| `frontend/src/pages/orgs/` | Switcher, member list, role editor |

### Modified

| Path | Change |
|---|---|
| `backend/pyproject.toml` | Two dependencies; extended import-linter contract |
| `backend/config/settings/base.py` | `AUTH_USER_MODEL`, new apps, JWT and cookie settings, throttles, spectacular |
| `backend/tests/test_architecture.py` | Vendor-SDK prohibition |
| `backend/api/v1/urls.py` | Mount the auth and org routers |
| `.env.example` | Email, JWT lifetime, and cookie variables |
| `frontend/src/App.tsx` | Routing and the auth provider |
| `website/` | Register and login entry points |

---

## Task Index

**Part A — Backend identity core (Tasks 1–9)**
1. Custom `User` model and the clean-database reset
2. Domain ports and the token primitive
3. Registration and email verification services
4. Authentication and password services
5. Email adapters and the Celery send task
6. API foundation — error envelope, pagination, OpenAPI
7. Cookie JWT authentication
8. Auth endpoints
9. Enforce the provider boundary as a test

**Part B — Organizations and RBAC (Tasks 10–15)**
10. Organization, membership, and role models
11. The permission catalogue and resolution
12. Organization creation and the last-owner rule
13. Invitations and membership management
14. `HasOrgPermission` and org-scoped endpoints
15. Registration creates an organization
15a. `/auth/me/` returns organization context

**Part C — Frontend and close-out (Tasks 16–21)**
16. API client with CSRF and refresh coalescing
17. Auth context and route protection
18. Auth screens
19. Organization management screens
20. Astro entry points
21. End-to-end flow and Phase 2 close-out

---

## Part A — Backend identity core

## Part A — Backend identity core

### Task 1: Custom `User` model and the clean-database reset

**Files:**
- Create: `backend/domains/accounts/__init__.py`, `apps.py`, `models.py`, `tests/__init__.py`, `tests/test_models.py`
- Modify: `backend/config/settings/base.py`

**Interfaces:**
- Consumes: nothing — this is the first Phase 2 task.
- Produces: `domains.accounts.models.User` with manager methods
  `create_user(email, password=None, **extra) -> User` and
  `create_superuser(email, password, **extra) -> User`; fields `email`,
  `is_active`, `is_staff`, `email_verified_at`, `date_joined`. Later tasks reach
  the user via `django.contrib.auth.get_user_model()`, never by direct import,
  except inside `domains/accounts` itself.

Read the `AUTH_USER_MODEL` warning in Global Constraints before starting.

- [ ] **Step 1: Destroy the Phase 1 database volume**

The existing volume migrated with `auth.User` and cannot accept a swap.

```bash
docker compose down -v
```

Expected: volumes removed. Do not run `docker compose up` yet — the new model
must exist before anything migrates.

- [ ] **Step 2: Write the failing test**

Create `backend/domains/accounts/tests/__init__.py` (empty) and
`backend/domains/accounts/tests/test_models.py`:

```python
"""The user model's own invariants, independent of any workflow."""

import pytest
from django.contrib.auth import get_user_model

pytestmark = pytest.mark.django_db

User = get_user_model()


def test_user_is_identified_by_email() -> None:
    user = User.objects.create_user(email="Person@Example.com", password="pw-12345")
    assert user.email == "person@example.com", "email must be normalised to lowercase"
    assert user.get_username() == "person@example.com"


def test_user_starts_unverified_and_inactive() -> None:
    user = User.objects.create_user(email="new@example.com", password="pw-12345")
    assert user.email_verified_at is None
    assert user.is_active is False, "a registrant is inactive until they verify"


def test_password_is_hashed_not_stored() -> None:
    user = User.objects.create_user(email="a@example.com", password="pw-12345")
    assert user.password != "pw-12345"
    assert user.check_password("pw-12345") is True


def test_email_is_unique_case_insensitively() -> None:
    User.objects.create_user(email="dup@example.com", password="pw-12345")
    with pytest.raises(Exception):
        User.objects.create_user(email="DUP@example.com", password="pw-12345")


def test_superuser_is_active_and_verified() -> None:
    admin = User.objects.create_superuser(email="admin@example.com", password="pw-12345")
    assert admin.is_staff is True
    assert admin.is_superuser is True
    assert admin.is_active is True, "an operator-created superuser can log in immediately"
```

- [ ] **Step 3: Run the test to verify it fails**

```bash
docker compose run --rm backend pytest domains/accounts/tests/test_models.py -v
```

Expected: collection error — `domains.accounts` does not exist.

- [ ] **Step 4: Write the app config**

Create `backend/domains/accounts/__init__.py` (empty) and
`backend/domains/accounts/apps.py`:

```python
from django.apps import AppConfig


class AccountsConfig(AppConfig):
    """The accounts domain is also a Django app, because it owns models.

    The app label is deliberately short (`accounts`, not `domains_accounts`) so
    migrations, table names, and `get_user_model()` lookups read naturally.
    """

    name = "domains.accounts"
    label = "accounts"
    default_auto_field = "django.db.models.BigAutoField"
```

- [ ] **Step 5: Write the model**

Create `backend/domains/accounts/models.py`:

```python
"""Identity data.

This module may import django.db and django.contrib.auth — the ORM and the
password hashers are the domain's own storage and cryptography, not a delivery
concern. It must not import django.http, rest_framework, api, tasks, or
integrations. See backend/tests/test_architecture.py.
"""

from __future__ import annotations

from typing import Any

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone


class UserManager(BaseUserManager["User"]):
    """Creates users with an email identifier instead of a username."""

    def create_user(self, email: str, password: str | None = None, **extra: Any) -> User:
        if not email:
            raise ValueError("An email address is required.")
        extra.setdefault("is_active", False)
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email: str, password: str, **extra: Any) -> User:
        extra.setdefault("is_staff", True)
        extra.setdefault("is_superuser", True)
        if extra["is_staff"] is not True or extra["is_superuser"] is not True:
            raise ValueError("A superuser must have is_staff and is_superuser set.")
        # A superuser is created by an operator, not by self-registration, so it
        # skips the verification gate that create_user applies.
        extra["is_active"] = True
        extra.setdefault("email_verified_at", timezone.now())
        return self.create_user(email, password, **extra)


class User(AbstractBaseUser, PermissionsMixin):
    """A person who can authenticate.

    Organization membership and roles live in domains/organizations — this model
    deliberately knows nothing about them, so identity stays separable from
    tenancy.
    """

    email = models.EmailField(unique=True)
    is_active = models.BooleanField(
        default=False,
        help_text="False until the email address is verified.",
    )
    is_staff = models.BooleanField(default=False)
    email_verified_at = models.DateTimeField(null=True, blank=True)
    date_joined = models.DateTimeField(default=timezone.now)

    objects: UserManager = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        ordering = ["email"]

    def __str__(self) -> str:
        return self.email

    @property
    def is_verified(self) -> bool:
        return self.email_verified_at is not None
```

- [ ] **Step 6: Register the app and the user model**

In `backend/config/settings/base.py`, add to `INSTALLED_APPS` immediately after
`"corsheaders",`:

```python
    "domains.accounts",
```

Then add directly below the `INSTALLED_APPS` block:

```python
# Substituting the user model is only possible on a database that has never
# migrated with a different one. See the Phase 2 plan's Global Constraints.
AUTH_USER_MODEL = "accounts.User"
```

- [ ] **Step 7: Generate the migration**

```bash
docker compose run --rm backend python manage.py makemigrations accounts
```

Expected: `Create model User` written to
`backend/domains/accounts/migrations/0001_initial.py`.

- [ ] **Step 8: Run the tests to verify they pass**

```bash
docker compose up -d
docker compose run --rm backend pytest domains/accounts/tests/test_models.py -v
```

Expected: 5 passed.

- [ ] **Step 9: Verify the whole suite still passes**

```bash
bash scripts/test.sh
```

Expected: `All checks passed.` If an architecture test fails, `models.py` has
imported something forbidden — fix the import, not the test.

- [ ] **Step 10: Commit**

```bash
git add backend/domains/accounts backend/config/settings/base.py
git commit -m "feat: add email-identified custom user model"
```

---

### Task 2: Domain ports and the token primitive

**Files:**
- Create: `backend/domains/accounts/ports.py`, `errors.py`, `tokens.py`
- Create: `backend/domains/accounts/tests/test_tokens.py`
- Modify: `backend/domains/accounts/models.py`

**Interfaces:**
- Consumes: `User` from Task 1.
- Produces:
  - `ports.EmailSender` — protocol with `send(*, to: str, subject: str, body: str) -> None`
  - `ports.Clock` — `Callable[[], datetime]`
  - `tokens.issue(model, *, user, lifetime, now) -> tuple[Model, str]`, returning
    the row and the **plaintext** token, which is returned once and never stored
  - `tokens.consume(model, *, raw_token, now) -> Model`, raising `InvalidToken`
  - `errors.AccountsError` and subclasses `EmailAlreadyRegistered`,
    `InvalidToken`, `InvalidCredentials`, `EmailNotVerified`

- [ ] **Step 1: Write the failing test**

Create `backend/domains/accounts/tests/test_tokens.py`:

```python
"""Token issuance and consumption.

Time is injected rather than read from the clock, so expiry is tested by moving
the clock forward instead of sleeping.
"""

import datetime as dt

import pytest

from domains.accounts import tokens
from domains.accounts.errors import InvalidToken
from domains.accounts.models import EmailVerificationToken, User

pytestmark = pytest.mark.django_db

LIFETIME = dt.timedelta(hours=24)
T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def user() -> User:
    return User.objects.create_user(email="a@example.com", password="pw-12345")


def test_issued_token_is_not_stored_in_plaintext(user: User) -> None:
    row, raw = tokens.issue(EmailVerificationToken, user=user, lifetime=LIFETIME, now=T0)
    assert row.token_hash != raw
    assert raw not in row.token_hash
    assert len(raw) >= 32, "the token needs enough entropy to resist guessing"


def test_valid_token_is_consumable(user: User) -> None:
    _, raw = tokens.issue(EmailVerificationToken, user=user, lifetime=LIFETIME, now=T0)
    consumed = tokens.consume(EmailVerificationToken, raw_token=raw, now=T0)
    assert consumed.user == user


def test_token_is_single_use(user: User) -> None:
    _, raw = tokens.issue(EmailVerificationToken, user=user, lifetime=LIFETIME, now=T0)
    tokens.consume(EmailVerificationToken, raw_token=raw, now=T0)
    with pytest.raises(InvalidToken):
        tokens.consume(EmailVerificationToken, raw_token=raw, now=T0)


def test_expired_token_is_rejected(user: User) -> None:
    _, raw = tokens.issue(EmailVerificationToken, user=user, lifetime=LIFETIME, now=T0)
    expired_at = T0 + LIFETIME + dt.timedelta(seconds=1)
    with pytest.raises(InvalidToken):
        tokens.consume(EmailVerificationToken, raw_token=raw, now=expired_at)


def test_unknown_token_is_rejected() -> None:
    with pytest.raises(InvalidToken):
        tokens.consume(EmailVerificationToken, raw_token="not-a-real-token", now=T0)
```

- [ ] **Step 2: Run the test to verify it fails**

```bash
docker compose run --rm backend pytest domains/accounts/tests/test_tokens.py -v
```

Expected: `ModuleNotFoundError: No module named 'domains.accounts.tokens'`.

- [ ] **Step 3: Write the ports**

Create `backend/domains/accounts/ports.py`:

```python
"""Interfaces the accounts domain requires of the outside world.

The domain declares these; integrations/ implements them. That direction is the
whole point — it is what lets Phase 4 swap the email provider without touching a
single line of identity logic.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from typing import Protocol

Clock = Callable[[], dt.datetime]


class EmailSender(Protocol):
    """Delivers a message. Implementations live in integrations/email/."""

    def send(self, *, to: str, subject: str, body: str) -> None: ...
```

- [ ] **Step 4: Write the errors**

Create `backend/domains/accounts/errors.py`:

```python
"""Domain exceptions.

Services raise these; the delivery layer translates them to HTTP responses. The
domain never raises an HTTP exception itself.
"""


class AccountsError(Exception):
    """Base class for every accounts domain failure."""


class EmailAlreadyRegistered(AccountsError):
    pass


class InvalidToken(AccountsError):
    """Unknown, expired, or already-used token."""


class InvalidCredentials(AccountsError):
    pass


class EmailNotVerified(AccountsError):
    pass
```

- [ ] **Step 5: Add the token models**

Append to `backend/domains/accounts/models.py`:

```python
class TokenBase(models.Model):
    """A single-use, expiring, hashed token.

    Only the hash is stored, so a database read cannot yield a live link.
    Nothing here can reconstruct the plaintext.
    """

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="%(class)ss")
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        abstract = True


class EmailVerificationToken(TokenBase):
    pass


class PasswordResetToken(TokenBase):
    pass
```

- [ ] **Step 6: Write the token module**

Create `backend/domains/accounts/tokens.py`:

```python
"""Issuing and consuming single-use tokens.

Generic over the token model so verification and password reset share one
audited implementation, rather than two near-identical ones that drift apart.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import secrets
from typing import TypeVar

from .errors import InvalidToken
from .models import TokenBase, User

T = TypeVar("T", bound=TokenBase)


def hash_token(raw_token: str) -> str:
    """SHA-256 is correct here, unlike for passwords.

    These tokens are 256 bits of cryptographic randomness, so they are not
    brute-forceable and need no key stretching. Passwords are low-entropy and
    must keep using Django's deliberately slow hashers.

    Public, not private, because domains/organizations reuses it for invitation
    tokens. An Invitation is keyed on an email address that may not yet have a
    user, so it cannot subclass TokenBase — but it must not grow a second,
    unaudited copy of the hashing either.
    """
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue(
    model: type[T],
    *,
    user: User,
    lifetime: dt.timedelta,
    now: dt.datetime,
) -> tuple[T, str]:
    """Create a token row and return it with the plaintext, which is not stored."""
    raw_token = secrets.token_urlsafe(32)
    row = model.objects.create(
        user=user,
        token_hash=hash_token(raw_token),
        expires_at=now + lifetime,
    )
    return row, raw_token


def consume(model: type[T], *, raw_token: str, now: dt.datetime) -> T:
    """Mark a token used and return it, or raise InvalidToken.

    Unknown, expired, and already-used tokens all raise the same error, so
    neither the caller nor an attacker can tell them apart.
    """
    try:
        row = model.objects.get(token_hash=hash_token(raw_token))
    except model.DoesNotExist as exc:
        raise InvalidToken("Unknown token.") from exc

    if row.used_at is not None:
        raise InvalidToken("Token already used.")
    if row.expires_at <= now:
        raise InvalidToken("Token expired.")

    row.used_at = now
    row.save(update_fields=["used_at"])
    return row
```

- [ ] **Step 7: Generate the migration**

```bash
docker compose run --rm backend python manage.py makemigrations accounts
```

Expected: `Create model EmailVerificationToken` and
`Create model PasswordResetToken`.

- [ ] **Step 8: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest domains/accounts/tests/ -v
```

Expected: 10 passed.

- [ ] **Step 9: Commit**

```bash
git add backend/domains/accounts
git commit -m "feat: add accounts domain ports and hashed single-use tokens"
```

---

### Task 3: Registration and email verification services

**Files:**
- Create: `backend/domains/accounts/services.py`
- Create: `backend/domains/accounts/tests/conftest.py`, `tests/test_registration.py`

**Interfaces:**
- Consumes: `tokens.issue`, `tokens.consume`, `ports.EmailSender`, `ports.Clock`,
  `errors.*` from Task 2.
- Produces:
  - `services.register_user(*, email, password, send_email, now, verification_url) -> User`
  - `services.verify_email(*, raw_token, now) -> User`
  - `services.VERIFICATION_LIFETIME: timedelta` (24 hours)

This is the first service that takes infrastructure as an argument, exactly as
`domains/health/services.py` does. Nothing in this module imports
`integrations/`.

- [ ] **Step 1: Write the fakes**

Create `backend/domains/accounts/tests/conftest.py`:

```python
"""Fakes shared by the accounts domain tests.

Business logic is tested through the domain with fakes, never through the API.
"""

from __future__ import annotations

import dataclasses
import datetime as dt


@dataclasses.dataclass
class SentEmail:
    to: str
    subject: str
    body: str


class FakeEmailSender:
    """Records messages instead of sending them. Satisfies ports.EmailSender."""

    def __init__(self) -> None:
        self.sent: list[SentEmail] = []

    def send(self, *, to: str, subject: str, body: str) -> None:
        self.sent.append(SentEmail(to=to, subject=subject, body=body))

    @property
    def last(self) -> SentEmail:
        assert self.sent, "expected an email to have been sent"
        return self.sent[-1]


T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)
```

- [ ] **Step 2: Write the failing test**

Create `backend/domains/accounts/tests/test_registration.py`:

```python
"""Registration and verification as business rules, tested with fakes."""

import datetime as dt

import pytest

from domains.accounts import services
from domains.accounts.errors import EmailAlreadyRegistered, InvalidToken
from domains.accounts.models import User

from .conftest import T0, FakeEmailSender

pytestmark = pytest.mark.django_db

URL = "https://app.example.com/verify"


def register(sender: FakeEmailSender, email: str = "new@example.com", now: dt.datetime = T0) -> User:
    return services.register_user(
        email=email,
        password="pw-12345",
        send_email=sender,
        now=now,
        verification_url=URL,
    )


def test_registration_creates_an_inactive_unverified_user() -> None:
    user = register(FakeEmailSender())
    assert user.is_active is False
    assert user.email_verified_at is None


def test_registration_sends_a_verification_link() -> None:
    sender = FakeEmailSender()
    register(sender)
    assert sender.last.to == "new@example.com"
    assert URL in sender.last.body, "the email must carry the verification link"


def test_the_emailed_token_is_not_the_stored_token() -> None:
    sender = FakeEmailSender()
    user = register(sender)
    stored = user.emailverificationtokens.get()
    assert stored.token_hash not in sender.last.body


def test_duplicate_registration_is_refused() -> None:
    sender = FakeEmailSender()
    register(sender)
    with pytest.raises(EmailAlreadyRegistered):
        register(sender)


def test_duplicate_registration_is_case_insensitive() -> None:
    sender = FakeEmailSender()
    register(sender, email="Person@Example.com")
    with pytest.raises(EmailAlreadyRegistered):
        register(sender, email="person@example.com")


def test_verification_activates_the_account() -> None:
    sender = FakeEmailSender()
    register(sender)
    raw = _token_from(sender.last.body)

    user = services.verify_email(raw_token=raw, now=T0)

    assert user.is_active is True
    assert user.email_verified_at == T0


def test_a_verification_token_cannot_be_reused() -> None:
    sender = FakeEmailSender()
    register(sender)
    raw = _token_from(sender.last.body)
    services.verify_email(raw_token=raw, now=T0)

    with pytest.raises(InvalidToken):
        services.verify_email(raw_token=raw, now=T0)


def test_verification_expires() -> None:
    sender = FakeEmailSender()
    register(sender)
    raw = _token_from(sender.last.body)
    too_late = T0 + services.VERIFICATION_LIFETIME + dt.timedelta(seconds=1)

    with pytest.raises(InvalidToken):
        services.verify_email(raw_token=raw, now=too_late)


def _token_from(body: str) -> str:
    """Pull the raw token off the end of the verification link in the email."""
    return body.split(URL + "?token=")[1].split()[0]
```

- [ ] **Step 3: Run the test to verify it fails**

```bash
docker compose run --rm backend pytest domains/accounts/tests/test_registration.py -v
```

Expected: `ImportError: cannot import name 'services'`.

- [ ] **Step 4: Write the services**

Create `backend/domains/accounts/services.py`:

```python
"""Account workflows.

Every function here receives its infrastructure as an argument — the email
sender and the current time. That is what makes these rules testable with fakes
and independent of how mail is actually delivered. See domains/health/services.py
for the pattern this follows.
"""

from __future__ import annotations

import datetime as dt

from . import tokens
from .errors import EmailAlreadyRegistered, InvalidToken
from .models import EmailVerificationToken, User
from .ports import EmailSender

VERIFICATION_LIFETIME = dt.timedelta(hours=24)

_VERIFICATION_SUBJECT = "Confirm your email address"


def register_user(
    *,
    email: str,
    password: str,
    send_email: EmailSender,
    now: dt.datetime,
    verification_url: str,
) -> User:
    """Create an unverified account and email a verification link.

    The account is inactive until the address is verified, so registering with
    someone else's email cannot produce a usable account.
    """
    normalised = email.strip().lower()
    if User.objects.filter(email=normalised).exists():
        raise EmailAlreadyRegistered(normalised)

    user = User.objects.create_user(email=normalised, password=password)
    _, raw_token = tokens.issue(
        EmailVerificationToken,
        user=user,
        lifetime=VERIFICATION_LIFETIME,
        now=now,
    )
    send_email.send(
        to=user.email,
        subject=_VERIFICATION_SUBJECT,
        body=(
            "Confirm your email address by opening this link:\n\n"
            f"{verification_url}?token={raw_token}\n\n"
            "The link expires in 24 hours."
        ),
    )
    return user


def verify_email(*, raw_token: str, now: dt.datetime) -> User:
    """Consume a verification token and activate the account."""
    row = tokens.consume(EmailVerificationToken, raw_token=raw_token, now=now)
    user = row.user
    user.email_verified_at = now
    user.is_active = True
    user.save(update_fields=["email_verified_at", "is_active"])
    return user


def resend_verification(
    *,
    email: str,
    send_email: EmailSender,
    now: dt.datetime,
    verification_url: str,
) -> None:
    """Re-issue a verification link, saying nothing about whether the account exists.

    Returning silently for unknown or already-verified addresses is deliberate:
    a caller-visible difference would turn this into an account-enumeration
    oracle.
    """
    user = User.objects.filter(email=email.strip().lower(), email_verified_at=None).first()
    if user is None:
        return

    _, raw_token = tokens.issue(
        EmailVerificationToken,
        user=user,
        lifetime=VERIFICATION_LIFETIME,
        now=now,
    )
    send_email.send(
        to=user.email,
        subject=_VERIFICATION_SUBJECT,
        body=(
            "Confirm your email address by opening this link:\n\n"
            f"{verification_url}?token={raw_token}\n\n"
            "The link expires in 24 hours."
        ),
    )
```

- [ ] **Step 5: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest domains/accounts/tests/test_registration.py -v
```

Expected: 8 passed.

- [ ] **Step 6: Commit**

```bash
git add backend/domains/accounts
git commit -m "feat: add registration and email verification services"
```

---

### Task 4: Authentication and password services

**Files:**
- Modify: `backend/domains/accounts/services.py`
- Create: `backend/domains/accounts/tests/test_authentication.py`, `tests/test_passwords.py`

**Interfaces:**
- Consumes: everything from Task 3.
- Produces:
  - `services.authenticate(*, email, password) -> User`, raising
    `InvalidCredentials` or `EmailNotVerified`
  - `services.change_password(*, user, current_password, new_password) -> None`
  - `services.request_password_reset(*, email, send_email, now, reset_url) -> None`
  - `services.reset_password(*, raw_token, new_password, now) -> User`
  - `services.deactivate_user(*, user) -> None` and `reactivate_user(*, user) -> None`
  - `services.RESET_LIFETIME: timedelta` (1 hour)

- [ ] **Step 1: Write the failing authentication test**

Create `backend/domains/accounts/tests/test_authentication.py`:

```python
"""Credential checking. Knows nothing about tokens, cookies, or HTTP."""

import pytest

from domains.accounts import services
from domains.accounts.errors import EmailNotVerified, InvalidCredentials
from domains.accounts.models import User

from .conftest import T0

pytestmark = pytest.mark.django_db


@pytest.fixture
def verified_user() -> User:
    user = User.objects.create_user(email="a@example.com", password="pw-12345")
    user.is_active = True
    user.email_verified_at = T0
    user.save()
    return user


def test_correct_credentials_return_the_user(verified_user: User) -> None:
    assert services.authenticate(email="a@example.com", password="pw-12345") == verified_user


def test_email_match_is_case_insensitive(verified_user: User) -> None:
    assert services.authenticate(email="A@Example.com", password="pw-12345") == verified_user


def test_wrong_password_is_refused(verified_user: User) -> None:
    with pytest.raises(InvalidCredentials):
        services.authenticate(email="a@example.com", password="wrong")


def test_unknown_email_is_refused_the_same_way() -> None:
    with pytest.raises(InvalidCredentials):
        services.authenticate(email="nobody@example.com", password="pw-12345")


def test_unverified_account_is_refused_distinctly() -> None:
    User.objects.create_user(email="new@example.com", password="pw-12345")
    with pytest.raises(EmailNotVerified):
        services.authenticate(email="new@example.com", password="pw-12345")


def test_deactivated_account_cannot_authenticate(verified_user: User) -> None:
    services.deactivate_user(user=verified_user)
    with pytest.raises(InvalidCredentials):
        services.authenticate(email="a@example.com", password="pw-12345")
```

- [ ] **Step 2: Write the failing password test**

Create `backend/domains/accounts/tests/test_passwords.py`:

```python
"""Password change and reset."""

import datetime as dt

import pytest

from domains.accounts import services
from domains.accounts.errors import InvalidCredentials, InvalidToken
from domains.accounts.models import User

from .conftest import T0, FakeEmailSender

pytestmark = pytest.mark.django_db

RESET_URL = "https://app.example.com/reset"


@pytest.fixture
def user() -> User:
    user = User.objects.create_user(email="a@example.com", password="pw-12345")
    user.is_active = True
    user.email_verified_at = T0
    user.save()
    return user


def test_change_password_requires_the_current_one(user: User) -> None:
    with pytest.raises(InvalidCredentials):
        services.change_password(user=user, current_password="wrong", new_password="pw-67890")


def test_change_password_replaces_the_hash(user: User) -> None:
    services.change_password(user=user, current_password="pw-12345", new_password="pw-67890")
    user.refresh_from_db()
    assert user.check_password("pw-67890") is True


def test_reset_request_emails_a_link(user: User) -> None:
    sender = FakeEmailSender()
    services.request_password_reset(
        email="a@example.com", send_email=sender, now=T0, reset_url=RESET_URL
    )
    assert RESET_URL in sender.last.body


def test_reset_request_for_an_unknown_address_sends_nothing_and_raises_nothing() -> None:
    sender = FakeEmailSender()
    services.request_password_reset(
        email="nobody@example.com", send_email=sender, now=T0, reset_url=RESET_URL
    )
    assert sender.sent == [], "an unknown address must not be told it is unknown"


def test_reset_sets_the_new_password(user: User) -> None:
    sender = FakeEmailSender()
    services.request_password_reset(
        email="a@example.com", send_email=sender, now=T0, reset_url=RESET_URL
    )
    raw = sender.last.body.split(RESET_URL + "?token=")[1].split()[0]

    services.reset_password(raw_token=raw, new_password="pw-67890", now=T0)

    user.refresh_from_db()
    assert user.check_password("pw-67890") is True


def test_reset_token_expires(user: User) -> None:
    sender = FakeEmailSender()
    services.request_password_reset(
        email="a@example.com", send_email=sender, now=T0, reset_url=RESET_URL
    )
    raw = sender.last.body.split(RESET_URL + "?token=")[1].split()[0]
    too_late = T0 + services.RESET_LIFETIME + dt.timedelta(seconds=1)

    with pytest.raises(InvalidToken):
        services.reset_password(raw_token=raw, new_password="pw-67890", now=too_late)
```

- [ ] **Step 3: Run both tests to verify they fail**

```bash
docker compose run --rm backend pytest domains/accounts/tests/test_authentication.py domains/accounts/tests/test_passwords.py -v
```

Expected: `AttributeError: module 'domains.accounts.services' has no attribute 'authenticate'`.

- [ ] **Step 4: Extend the services**

Append to `backend/domains/accounts/services.py`:

```python
RESET_LIFETIME = dt.timedelta(hours=1)

_RESET_SUBJECT = "Reset your password"


def authenticate(*, email: str, password: str) -> User:
    """Return the user for these credentials, or raise.

    An unknown email and a wrong password raise the same error, so the caller
    cannot use this to discover which addresses are registered. An unverified
    address raises a distinct error because the user needs actionable guidance
    and has already proven they know the password.
    """
    user = User.objects.filter(email=email.strip().lower()).first()
    if user is None or not user.check_password(password):
        raise InvalidCredentials("Invalid email or password.")
    if not user.is_verified:
        raise EmailNotVerified(user.email)
    if not user.is_active:
        raise InvalidCredentials("Invalid email or password.")
    return user


def change_password(*, user: User, current_password: str, new_password: str) -> None:
    """Replace a password, proving ownership with the current one."""
    if not user.check_password(current_password):
        raise InvalidCredentials("Current password is incorrect.")
    user.set_password(new_password)
    user.save(update_fields=["password"])


def request_password_reset(
    *,
    email: str,
    send_email: EmailSender,
    now: dt.datetime,
    reset_url: str,
) -> None:
    """Email a reset link if the address is registered; say nothing either way.

    This returns None for both known and unknown addresses. The delivery layer
    responds 204 regardless, so the endpoint cannot be used to enumerate
    accounts.
    """
    user = User.objects.filter(email=email.strip().lower(), is_active=True).first()
    if user is None:
        return

    _, raw_token = tokens.issue(
        PasswordResetToken, user=user, lifetime=RESET_LIFETIME, now=now
    )
    send_email.send(
        to=user.email,
        subject=_RESET_SUBJECT,
        body=(
            "Reset your password by opening this link:\n\n"
            f"{reset_url}?token={raw_token}\n\n"
            "The link expires in one hour. If you did not request this, ignore it."
        ),
    )


def reset_password(*, raw_token: str, new_password: str, now: dt.datetime) -> User:
    """Consume a reset token and set a new password."""
    row = tokens.consume(PasswordResetToken, raw_token=raw_token, now=now)
    user = row.user
    user.set_password(new_password)
    user.save(update_fields=["password"])
    return user


def deactivate_user(*, user: User) -> None:
    """Suspend an account without deleting it."""
    user.is_active = False
    user.save(update_fields=["is_active"])


def reactivate_user(*, user: User) -> None:
    """Restore a suspended account. Verification status is unaffected."""
    user.is_active = True
    user.save(update_fields=["is_active"])
```

Extend the imports at the top of the same file:

```python
from .errors import EmailAlreadyRegistered, EmailNotVerified, InvalidCredentials, InvalidToken
from .models import EmailVerificationToken, PasswordResetToken, User
```

`InvalidToken` is imported for re-export to the delivery layer; ruff will flag
it as unused if the delivery layer does not import it from here — in that case
remove it and import it from `errors` at the call site instead.

- [ ] **Step 5: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest domains/accounts/tests/ -v
```

Expected: 24 passed.

- [ ] **Step 6: Run the full gate**

```bash
bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 7: Commit**

```bash
git add backend/domains/accounts
git commit -m "feat: add authentication, password change, and reset services"
```

---

### Task 5: Email adapters and the Celery send task

**Files:**
- Create: `backend/integrations/email/__init__.py`, `backend/integrations/email/console.py`, `backend/integrations/email/smtp.py`, `backend/integrations/email/queued.py`
- Create: `backend/integrations/tests/test_email.py`
- Create: `backend/tasks/email.py`, `backend/tasks/tests/test_email.py`
- Modify: `backend/config/settings/base.py`, `.env.example`

**Interfaces:**
- Consumes: `domains.accounts.ports.EmailSender` — the protocol declared in Task 2,
  `send(self, *, to: str, subject: str, body: str) -> None`.
- Produces:
  - `integrations.email.console.ConsoleEmailSender` — implements `EmailSender`, logs
  - `integrations.email.smtp.SmtpEmailSender` — implements `EmailSender` over Django mail
  - `integrations.email.get_email_sender() -> EmailSender` — selects by
    `settings.EMAIL_BACKEND_ADAPTER` (`"console"` | `"smtp"`, default `"console"`)
  - `integrations.email.queued.QueuedEmailSender` — implements `EmailSender` by enqueueing
    `tasks.email.send_email_task`; this is what the delivery layer injects into domain
    services so mail never blocks a request
  - `tasks.email.send_email_task(to: str, subject: str, body: str) -> None` — Celery task

The direction matters: `domains/` declares the protocol, `integrations/` implements it.
Nothing in `domains/accounts` imports this package, now or ever.

- [ ] **Step 1: Write the failing adapter test**

Create `backend/integrations/tests/test_email.py`:

```python
"""Email adapters are thin. They deliver a message and make no decisions.

The factory is tested because "which adapter is live" is configuration, and
configuration that is never asserted is configuration that silently drifts.
"""

from __future__ import annotations

import logging
from unittest import mock

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import override_settings

from integrations.email import get_email_sender
from integrations.email.console import ConsoleEmailSender
from integrations.email.queued import QueuedEmailSender
from integrations.email.smtp import SmtpEmailSender


def test_console_sender_writes_the_whole_message_to_the_log(
    caplog: pytest.LogCaptureFixture,
) -> None:
    with caplog.at_level(logging.INFO, logger="integrations.email.console"):
        ConsoleEmailSender().send(to="a@example.com", subject="Hi", body="the body")

    logged = caplog.text
    assert "a@example.com" in logged
    assert "Hi" in logged
    assert "the body" in logged, "a developer must be able to click the link from the log"


@override_settings(EMAIL_BACKEND_ADAPTER="console")
def test_the_default_adapter_is_the_console_one() -> None:
    assert isinstance(get_email_sender(), ConsoleEmailSender)


@override_settings(EMAIL_BACKEND_ADAPTER="smtp")
def test_the_smtp_adapter_is_selectable_by_configuration() -> None:
    assert isinstance(get_email_sender(), SmtpEmailSender)


@override_settings(EMAIL_BACKEND_ADAPTER="carrier-pigeon")
def test_an_unknown_adapter_fails_loudly() -> None:
    with pytest.raises(ImproperlyConfigured) as exc:
        get_email_sender()
    assert "carrier-pigeon" in str(exc.value)


@override_settings(DEFAULT_FROM_EMAIL="no-reply@example.com")
def test_smtp_sender_delegates_to_djangos_mail_backend() -> None:
    with mock.patch("integrations.email.smtp.send_mail") as send_mail:
        SmtpEmailSender().send(to="a@example.com", subject="Hi", body="the body")

    send_mail.assert_called_once_with(
        subject="Hi",
        message="the body",
        from_email="no-reply@example.com",
        recipient_list=["a@example.com"],
        fail_silently=False,
    )


def test_queued_sender_enqueues_instead_of_delivering() -> None:
    with mock.patch("integrations.email.queued.send_email_task") as task:
        QueuedEmailSender().send(to="a@example.com", subject="Hi", body="the body")

    task.delay.assert_called_once_with(
        to="a@example.com", subject="Hi", body="the body"
    )
```

- [ ] **Step 2: Run the test to verify it fails**

```bash
docker compose run --rm backend pytest integrations/tests/test_email.py -v
```

Expected: `ModuleNotFoundError: No module named 'integrations.email'`.

- [ ] **Step 3: Write the console adapter**

Create `backend/integrations/email/console.py`:

```python
"""An EmailSender that logs instead of delivering.

This is the development default because it makes verification and reset links
readable in `docker compose logs -f backend` without standing up a mail server,
and because a template that ships an SMTP default will eventually mail a real
stranger from someone's laptop.
"""

from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


class ConsoleEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str) -> None:
        logger.info("EMAIL to=%s subject=%s\n%s", to, subject, body)
```

- [ ] **Step 4: Write the SMTP adapter**

Create `backend/integrations/email/smtp.py`:

```python
"""An EmailSender backed by Django's configured mail backend.

Django's own EMAIL_BACKEND setting decides the transport; this class only
adapts the domain's port to it. Phase 4 replaces this file with a provider SDK
adapter and no identity flow changes, which is the entire point of the port.
"""

from __future__ import annotations

from django.conf import settings
from django.core.mail import send_mail


class SmtpEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str) -> None:
        # fail_silently=False on purpose: a swallowed delivery failure is a user
        # who never receives their verification link and a log that says nothing.
        send_mail(
            subject=subject,
            message=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[to],
            fail_silently=False,
        )
```

- [ ] **Step 5: Write the factory**

Create `backend/integrations/email/__init__.py`:

```python
"""Selection of the live email adapter.

One place decides which implementation is in use, driven by an environment
variable, so swapping providers is a deployment change rather than a code
change. Callers depend on the protocol, never on a concrete class.
"""

from __future__ import annotations

from collections.abc import Callable

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from domains.accounts.ports import EmailSender

from .console import ConsoleEmailSender
from .smtp import SmtpEmailSender

_ADAPTERS: dict[str, Callable[[], EmailSender]] = {
    "console": ConsoleEmailSender,
    "smtp": SmtpEmailSender,
}


def get_email_sender() -> EmailSender:
    """Return the adapter named by EMAIL_BACKEND_ADAPTER.

    An unknown name raises rather than falling back to the console, because a
    silent fallback in production means mail stops arriving with no error
    anywhere.
    """
    name = str(settings.EMAIL_BACKEND_ADAPTER)
    try:
        build = _ADAPTERS[name]
    except KeyError as exc:
        known = ", ".join(sorted(_ADAPTERS))
        raise ImproperlyConfigured(
            f"EMAIL_BACKEND_ADAPTER={name!r} is not a known email adapter. Expected one of: {known}."
        ) from exc
    return build()


__all__ = ["ConsoleEmailSender", "SmtpEmailSender", "get_email_sender"]
```

- [ ] **Step 6: Write the queueing adapter**

Create `backend/integrations/email/queued.py`:

```python
"""An EmailSender that hands the message to Celery instead of sending it.

Domain services take an EmailSender and call send(); they must not know whether
delivery is synchronous. This adapter is what the delivery layer injects, so a
slow or unreachable mail provider cannot make a registration request hang.

It lives in integrations/ rather than tasks/ because it is an adapter for a
domain-declared port, and because api/ and tasks/ are sibling layers that do not
import one another.
"""

from __future__ import annotations

from tasks.email import send_email_task


class QueuedEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str) -> None:
        send_email_task.delay(to=to, subject=subject, body=body)
```

- [ ] **Step 7: Write the failing task test**

Create `backend/tasks/tests/test_email.py`:

```python
"""The send task is a wrapper. It resolves the adapter, delegates, and — when
delivery fails — logs and re-raises so Celery records the failure. A task that
swallows its exception is a task nobody can alert on."""

from __future__ import annotations

import logging
from unittest import mock

import pytest

from config.celery import app
from tasks.email import send_email_task


def test_the_task_is_registered() -> None:
    assert "tasks.email.send_email" in app.tasks


def test_the_task_delegates_to_the_configured_adapter() -> None:
    sender = mock.Mock()
    with mock.patch("tasks.email.get_email_sender", return_value=sender):
        send_email_task.apply(
            kwargs={"to": "a@example.com", "subject": "Hi", "body": "the body"}
        ).get()

    sender.send.assert_called_once_with(to="a@example.com", subject="Hi", body="the body")


def test_a_delivery_failure_is_logged_and_re_raised(caplog: pytest.LogCaptureFixture) -> None:
    sender = mock.Mock()
    sender.send.side_effect = RuntimeError("mail server refused the connection")

    with (
        mock.patch("tasks.email.get_email_sender", return_value=sender),
        caplog.at_level(logging.ERROR, logger="tasks.email"),
        pytest.raises(RuntimeError),
    ):
        # .apply() runs inline and, unlike .delay(), re-raises rather than
        # returning a failed AsyncResult, so the propagation is assertable.
        send_email_task.apply(
            kwargs={"to": "a@example.com", "subject": "Hi", "body": "x"},
            throw=True,
        ).get()

    assert "a@example.com" in caplog.text
    assert "mail server refused the connection" in caplog.text


def test_the_task_retries_with_backoff() -> None:
    """Transient SMTP failures are the normal case, so the task must retry."""
    assert send_email_task.autoretry_for == (Exception,)
    assert send_email_task.retry_backoff is True
    assert send_email_task.max_retries == 5
```

- [ ] **Step 8: Run the task test to verify it fails**

```bash
docker compose run --rm backend pytest tasks/tests/test_email.py -v
```

Expected: `ModuleNotFoundError: No module named 'tasks.email'`.

- [ ] **Step 9: Write the task**

Create `backend/tasks/email.py`:

```python
"""Mail delivery, off the request path.

This task is deliberately thin: it resolves the adapter and delegates. There is
no business rule here about who gets mail or what it says — that lives in
domains/accounts/services.py, which decided before the message was ever queued.
"""

from __future__ import annotations

import logging
from typing import Any

from celery import shared_task

from integrations.email import get_email_sender

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="tasks.email.send_email",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def send_email_task(self: Any, to: str, subject: str, body: str) -> None:
    """Deliver one message through the configured adapter.

    `self` is annotated Any because celery ships no py.typed marker and the
    bound task type cannot be named honestly here — the same compromise
    integrations/probes.py makes for `app.control`.

    The exception is logged and re-raised rather than absorbed. Re-raising is
    what marks the task FAILED in the result backend and what lets autoretry
    fire; absorbing it would make a mail outage invisible.
    """
    try:
        get_email_sender().send(to=to, subject=subject, body=body)
    except Exception as exc:
        logger.error(
            "email delivery failed: to=%s subject=%s attempt=%s error=%s",
            to,
            subject,
            self.request.retries,
            exc,
        )
        raise
```

- [ ] **Step 10: Add the email settings**

In `backend/config/settings/base.py`, add directly below the `CELERY_*` block:

```python
# --- Email ------------------------------------------------------------------
# EMAIL_BACKEND_ADAPTER selects the integrations/email/ implementation the
# application uses. It is NOT Django's EMAIL_BACKEND, which the smtp adapter
# delegates to; the two are different layers and both may be set.
EMAIL_BACKEND_ADAPTER = env("EMAIL_BACKEND_ADAPTER", default="console")
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", default="no-reply@localhost")
EMAIL_HOST = env("EMAIL_HOST", default="localhost")
EMAIL_PORT = env.int("EMAIL_PORT", default=1025)
EMAIL_HOST_USER = env("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = env("EMAIL_HOST_PASSWORD", default="")
EMAIL_USE_TLS = env.bool("EMAIL_USE_TLS", default=False)
```

- [ ] **Step 11: Document the new environment variables**

In `.env.example`, add after the `# --- Celery ---` block:

```bash
# --- Email ------------------------------------------------------------------
# EMAIL_BACKEND_ADAPTER selects the adapter in backend/integrations/email/.
#   console  writes the whole message to the backend log — the development
#            default, so verification and reset links are readable in
#            `docker compose logs -f backend` with no mail server running.
#   smtp     delivers through Django's mail backend using the EMAIL_HOST
#            settings below.
# Any other value fails at send time rather than falling back silently.
EMAIL_BACKEND_ADAPTER=console
DEFAULT_FROM_EMAIL=no-reply@localhost
EMAIL_HOST=localhost
EMAIL_PORT=1025
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
EMAIL_USE_TLS=False
```

- [ ] **Step 12: Run both test files to verify they pass**

```bash
docker compose run --rm backend pytest integrations/tests/test_email.py tasks/tests/test_email.py -v
```

Expected: 10 passed — 6 adapter tests and 4 task tests.

- [ ] **Step 13: Run the full gate**

```bash
docker compose up -d && bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 14: Commit**

```bash
git add backend/integrations backend/tasks backend/config/settings/base.py .env.example
git commit -m "feat: add email adapters behind the domain port and a Celery send task"
```

---

### Task 6: API foundation — error envelope, pagination, OpenAPI

**Files:**
- Create: `backend/api/v1/errors.py`, `backend/api/v1/tests/test_errors.py`, `backend/api/v1/tests/test_schema.py`
- Modify: `backend/pyproject.toml`, `backend/config/settings/base.py`, `backend/config/urls.py`

**Interfaces:**
- Consumes: nothing from earlier Phase 2 tasks. This is the shape Tasks 8 and 14 fill in.
- Produces:
  - `api.v1.errors.api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None`
    — every DRF-handled failure becomes
    `{"error": {"code": str, "message": str, "details": Any | None}}`
  - `api.v1.errors.CodedAPIException` — an `APIException` subclass carrying a stable
    machine-readable `default_code`, which Task 8 subclasses per auth failure
  - `GET /api/v1/schema/` and `GET /api/v1/docs/`

Pagination is already configured: `base.py` sets `DEFAULT_PAGINATION_CLASS` to
`rest_framework.pagination.PageNumberPagination` with `PAGE_SIZE = 25`. Verify it,
do not add a second declaration.

- [ ] **Step 1: Write the failing error-envelope test**

Create `backend/api/v1/tests/test_errors.py`:

```python
"""One error shape for the whole API.

Clients parse errors. If Phase 2 returns {"detail": ...}, Phase 3 returns
{"errors": [...]}, and Phase 4 returns something else again, every generated
product writes three error handlers. This handler is what makes that a single
shape that later phases extend rather than replace.
"""

from __future__ import annotations

from typing import Any

from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.test import APIClient

from api.v1.errors import CodedAPIException, api_exception_handler

CONTEXT: dict[str, Any] = {}


def _envelope(exc: Exception) -> dict[str, Any]:
    response = api_exception_handler(exc, CONTEXT)
    assert isinstance(response, Response)
    data: dict[str, Any] = response.data
    return data


def test_a_validation_error_reports_the_offending_fields() -> None:
    exc = exceptions.ValidationError({"email": ["This field is required."]})

    body = _envelope(exc)

    assert body["error"]["code"] == "validation_error"
    assert body["error"]["details"] == {"email": ["This field is required."]}


def test_a_simple_error_carries_its_message_and_no_details() -> None:
    body = _envelope(exceptions.NotFound())

    assert body["error"]["code"] == "not_found"
    assert body["error"]["message"] == "Not found."
    assert body["error"]["details"] is None


def test_a_coded_exception_keeps_its_own_code() -> None:
    class Teapot(CodedAPIException):
        status_code = 418
        default_detail = "I am a teapot."
        default_code = "teapot"

    body = _envelope(Teapot())

    assert body["error"]["code"] == "teapot"
    assert body["error"]["message"] == "I am a teapot."


def test_an_unrecognised_exception_is_not_swallowed() -> None:
    """Anything DRF will not handle must keep bubbling up to become a 500.

    Wrapping a programming error in a tidy envelope hides it from error
    tracking, which is worse than a stack trace.
    """
    assert api_exception_handler(ZeroDivisionError("boom"), CONTEXT) is None


def test_the_envelope_is_applied_to_a_real_request() -> None:
    """The handler is only useful if it is actually wired into settings."""
    response = APIClient().post("/api/v1/health/", {})

    assert response.status_code == 405
    assert response.json() == {
        "error": {
            "code": "method_not_allowed",
            "message": 'Method "POST" not allowed.',
            "details": None,
        }
    }
```

- [ ] **Step 2: Write the failing schema test**

Create `backend/api/v1/tests/test_schema.py`:

```python
"""OpenAPI generation, established once so later phases inherit it."""

from __future__ import annotations

from rest_framework.test import APIClient


def test_the_schema_endpoint_serves_an_openapi_document() -> None:
    response = APIClient().get("/api/v1/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")

    assert response.status_code == 200
    document = response.json()
    assert document["openapi"].startswith("3.")
    assert "/api/v1/health/" in document["paths"]


def test_the_docs_endpoint_is_served() -> None:
    response = APIClient().get("/api/v1/docs/")

    assert response.status_code == 200


def test_list_endpoints_are_paginated_by_default() -> None:
    """Pagination came with Phase 1's REST_FRAMEWORK block; assert it, so a
    later edit that drops it fails here rather than in production."""
    from django.conf import settings

    assert (
        settings.REST_FRAMEWORK["DEFAULT_PAGINATION_CLASS"]
        == "rest_framework.pagination.PageNumberPagination"
    )
    assert settings.REST_FRAMEWORK["PAGE_SIZE"] == 25
```

- [ ] **Step 3: Run both tests to verify they fail**

```bash
docker compose run --rm backend pytest api/v1/tests/test_errors.py api/v1/tests/test_schema.py -v
```

Expected: `ModuleNotFoundError: No module named 'api.v1.errors'` for the first file
and 404s for the schema endpoints in the second.

- [ ] **Step 4: Add drf-spectacular to the dependencies**

In `backend/pyproject.toml`, add to `[project].dependencies`:

```toml
    "drf-spectacular>=0.30,<0.31",
```

Rebuild so the package is present:

```bash
docker compose build backend
```

Expected: `drf-spectacular` installed.

- [ ] **Step 5: Write the exception handler**

Create `backend/api/v1/errors.py`:

```python
"""The API's single error shape.

DRF's default handler returns whatever shape each exception happens to carry —
a string for NotFound, a dict for ValidationError, a list for some others. This
normalises all of them to one envelope so a client writes one parser:

    {"error": {"code": "...", "message": "...", "details": ... | null}}

`code` is the contract. It is machine-readable and stable; `message` is for
humans and may be reworded freely.
"""

from __future__ import annotations

from typing import Any

from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class CodedAPIException(exceptions.APIException):
    """An APIException whose `default_code` is part of the API contract.

    Delivery-layer translations of domain errors subclass this, so the mapping
    from a domain failure to a client-visible code lives in one place per
    failure rather than being spelled out at each raise site.
    """

    status_code = 400
    default_detail = "The request could not be processed."
    default_code = "error"


def _code_of(exc: Exception) -> str:
    detail = getattr(exc, "detail", None)
    # DRF's ErrorDetail is a str subclass carrying `.code`; prefer it, because
    # raise-site codes are more specific than the class default.
    code = getattr(detail, "code", None) or getattr(exc, "default_code", None)
    return str(code) if code else "error"


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Rewrite every DRF-handled failure into the shared envelope.

    Returning None for anything DRF does not recognise is deliberate: an
    unhandled exception must stay unhandled so it surfaces as a 500 and reaches
    error tracking, instead of being disguised as a tidy 400.
    """
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    details: Any = None
    if isinstance(exc, exceptions.ValidationError):
        code = "validation_error"
        message = "The request payload is invalid."
        details = response.data
    elif isinstance(response.data, dict | list):
        code = _code_of(exc)
        detail = getattr(exc, "detail", None)
        message = str(detail) if isinstance(detail, str) else "The request could not be processed."
        details = response.data if isinstance(response.data, list) else None
    else:
        code = _code_of(exc)
        message = str(response.data)

    response.data = {"error": {"code": code, "message": message, "details": details}}
    return response
```

Note on the middle branch: DRF wraps a plain string detail as `{"detail": "..."}`,
so `message` is taken from `exc.detail` rather than from `response.data`, and
`details` stays `None` — the message is not repeated as its own detail payload.

- [ ] **Step 6: Wire the handler and drf-spectacular into settings**

In `backend/config/settings/base.py`, add `"drf_spectacular",` to `INSTALLED_APPS`
immediately after `"rest_framework",`, then replace the `REST_FRAMEWORK` block with:

```python
REST_FRAMEWORK = {
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 25,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "EXCEPTION_HANDLER": "api.v1.errors.api_exception_handler",
}

# The generated schema is the API's published contract, so it is described here
# rather than left to drf-spectacular's placeholder defaults.
SPECTACULAR_SETTINGS = {
    "TITLE": "Project API",
    "DESCRIPTION": "Replace this description in the product generated from the template.",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": "/api/v1",
    "COMPONENT_SPLIT_REQUEST": True,
}
```

- [ ] **Step 7: Add the schema and docs URLs**

Replace `backend/config/urls.py` with:

```python
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

urlpatterns = [
    path("admin/", admin.site.urls),
    # Declared ahead of the v1 include so the schema routes are not shadowed by
    # any catch-all a later phase adds inside api/v1/urls.py.
    path("api/v1/schema/", SpectacularAPIView.as_view(), name="schema"),
    path(
        "api/v1/docs/",
        SpectacularSwaggerView.as_view(url_name="schema"),
        name="docs",
    ),
    path("api/v1/", include("api.v1.urls")),
]
```

- [ ] **Step 8: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest api/v1/tests/ -v
```

Expected: 11 passed — 3 pre-existing health-view tests, 5 error tests, 3 schema tests.

- [ ] **Step 9: Run the full gate**

```bash
docker compose up -d --build && bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 10: Commit**

```bash
git add backend/api backend/config backend/pyproject.toml
git commit -m "feat: add shared error envelope and OpenAPI schema generation"
```

---

### Task 7: Cookie JWT authentication

**Files:**
- Create: `backend/api/v1/authentication.py`, `backend/api/v1/tests/test_authentication.py`
- Modify: `backend/pyproject.toml`, `backend/config/settings/base.py`, `.env.example`

**Interfaces:**
- Consumes: `domains.accounts.models.User` via `AUTH_USER_MODEL` (Task 1).
- Produces:
  - `api.v1.authentication.CookieJWTAuthentication` — a `JWTAuthentication` subclass that
    reads the access token from the `access` cookie and ignores the `Authorization` header
  - Settings `AUTH_COOKIE_ACCESS_NAME`, `AUTH_COOKIE_REFRESH_NAME`, `AUTH_COOKIE_SECURE`,
    `AUTH_COOKIE_SAMESITE`, `AUTH_COOKIE_DOMAIN`, `AUTH_COOKIE_REFRESH_PATH`, and
    `SIMPLE_JWT` — consumed by Task 8's cookie helpers

The domain knows nothing about any of this. `domains.accounts.services.authenticate`
returns a user; everything token-shaped is here, which is what makes swapping to opaque
sessions a delivery-layer change.

- [ ] **Step 1: Add simplejwt to the dependencies**

In `backend/pyproject.toml`, add to `[project].dependencies`:

```toml
    "djangorestframework-simplejwt>=5.5,<5.6",
```

Do not add `pyjwt` — simplejwt brings it transitively, and a second pin can only drift.

```bash
docker compose build backend
```

Expected: `djangorestframework-simplejwt` and `pyjwt` installed.

- [ ] **Step 2: Write the failing test**

Create `backend/api/v1/tests/test_authentication.py`:

```python
"""The token lives in an httpOnly cookie, so this class is what makes DRF find it.

Because JavaScript cannot read an httpOnly cookie, it also cannot set an
Authorization header — which is exactly why this class exists and why CSRF
protection (Task 8) becomes mandatory alongside it.
"""

from __future__ import annotations

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIRequestFactory
from rest_framework_simplejwt.tokens import RefreshToken

from api.v1.authentication import CookieJWTAuthentication

pytestmark = pytest.mark.django_db

User = get_user_model()


@pytest.fixture
def user():  # type: ignore[no-untyped-def]
    person = User.objects.create_user(email="a@example.com", password="pw-12345")
    person.is_active = True
    person.save(update_fields=["is_active"])
    return person


def _request_with_cookies(**cookies: str):  # type: ignore[no-untyped-def]
    request = APIRequestFactory().get("/api/v1/health/")
    request.COOKIES.update(cookies)
    return request


def test_a_valid_access_cookie_authenticates(user) -> None:  # type: ignore[no-untyped-def]
    access = str(RefreshToken.for_user(user).access_token)

    result = CookieJWTAuthentication().authenticate(_request_with_cookies(access=access))

    assert result is not None
    assert result[0] == user


def test_no_cookie_means_no_authentication_attempt() -> None:
    """Returning None, not raising, lets AllowAny endpoints stay anonymous."""
    assert CookieJWTAuthentication().authenticate(_request_with_cookies()) is None


def test_a_garbage_cookie_is_rejected() -> None:
    with pytest.raises(AuthenticationFailed):
        CookieJWTAuthentication().authenticate(_request_with_cookies(access="not-a-jwt"))


def test_an_authorization_header_is_ignored(user) -> None:  # type: ignore[no-untyped-def]
    """Accepting the header too would reopen the XSS exfiltration path the
    httpOnly cookie was chosen to close."""
    access = str(RefreshToken.for_user(user).access_token)
    request = APIRequestFactory().get("/api/v1/health/", HTTP_AUTHORIZATION=f"Bearer {access}")

    assert CookieJWTAuthentication().authenticate(request) is None


def test_token_lifetimes_and_rotation_are_configured() -> None:
    import datetime as dt

    assert settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"] == dt.timedelta(minutes=15)
    assert settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"] == dt.timedelta(days=14)
    assert settings.SIMPLE_JWT["ROTATE_REFRESH_TOKENS"] is True
    assert settings.SIMPLE_JWT["BLACKLIST_AFTER_ROTATION"] is True
```

- [ ] **Step 3: Run the test to verify it fails**

```bash
docker compose run --rm backend pytest api/v1/tests/test_authentication.py -v
```

Expected: `ModuleNotFoundError: No module named 'api.v1.authentication'`.

- [ ] **Step 4: Add the JWT and cookie settings**

In `backend/config/settings/base.py`, add `"rest_framework_simplejwt.token_blacklist",`
to `INSTALLED_APPS` immediately after `"drf_spectacular",`. Then add the following below
the `REST_FRAMEWORK` / `SPECTACULAR_SETTINGS` blocks:

```python
import datetime as dt  # noqa: E402  (grouped with the JWT settings it serves)

# --- Session tokens ---------------------------------------------------------
# Short access tokens keep the damage window small; long refresh tokens keep
# users logged in. Rotation plus blacklisting is what turns a stateless JWT into
# something that can actually be revoked at logout.
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": dt.timedelta(minutes=env.int("JWT_ACCESS_LIFETIME_MINUTES", 15)),
    "REFRESH_TOKEN_LIFETIME": dt.timedelta(days=env.int("JWT_REFRESH_LIFETIME_DAYS", 14)),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
    "UPDATE_LAST_LOGIN": False,
    "SIGNING_KEY": SECRET_KEY,
    "AUTH_HEADER_TYPES": ("Bearer",),
}

# --- Auth cookies -----------------------------------------------------------
# Both cookies are httpOnly and set by the delivery layer only. SameSite=Lax
# requires the app and the API to be same-site in production (app.example.com
# and api.example.com); hosting them on different registrable domains forces
# SameSite=None and materially weakens the CSRF story. See .env.example.
AUTH_COOKIE_ACCESS_NAME = env("AUTH_COOKIE_ACCESS_NAME", default="access")
AUTH_COOKIE_REFRESH_NAME = env("AUTH_COOKIE_REFRESH_NAME", default="refresh")
AUTH_COOKIE_SECURE = env.bool("AUTH_COOKIE_SECURE", default=False)
AUTH_COOKIE_SAMESITE = env("AUTH_COOKIE_SAMESITE", default="Lax")
AUTH_COOKIE_DOMAIN = env("AUTH_COOKIE_DOMAIN", default=None)
# The refresh cookie is path-scoped so it is not attached to ordinary API calls
# and therefore is not exposed on every request.
AUTH_COOKIE_REFRESH_PATH = env("AUTH_COOKIE_REFRESH_PATH", default="/api/v1/auth/refresh/")
```

Then, in `backend/config/settings/prod.py`, add below `CSRF_COOKIE_SECURE = True`:

```python
# Production is HTTPS-only (SECURE_SSL_REDIRECT above), so the auth cookies are
# Secure regardless of what the environment says.
AUTH_COOKIE_SECURE = True
```

- [ ] **Step 5: Write the authentication class**

Create `backend/api/v1/authentication.py`:

```python
"""Reading the access token from a cookie instead of a header.

simplejwt's JWTAuthentication expects `Authorization: Bearer <token>`. That
requires JavaScript to hold the token, which means an XSS bug can exfiltrate a
session. Storing it in an httpOnly cookie removes that path, at the cost of
making CSRF protection mandatory — see api/v1/auth/csrf.py.

Only the token's *location* changes here. Signature verification, expiry, and
user lookup remain simplejwt's, which is the code that should own them.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from rest_framework.request import Request
from rest_framework_simplejwt.authentication import JWTAuthentication


class CookieJWTAuthentication(JWTAuthentication):
    """Authenticate from the access cookie, ignoring the Authorization header.

    The header is deliberately not consulted as a fallback: accepting it would
    reopen the exact exfiltration path the cookie was chosen to close, and a
    fallback that is never exercised in the app is a fallback nobody notices is
    being abused.
    """

    def authenticate(self, request: Request) -> tuple[Any, Any] | None:
        raw_token = request.COOKIES.get(settings.AUTH_COOKIE_ACCESS_NAME)
        if not raw_token:
            # None, not an exception: an anonymous request to an AllowAny
            # endpoint is legitimate, and raising here would break it.
            return None

        validated_token = self.get_validated_token(raw_token)
        return self.get_user(validated_token), validated_token
```

- [ ] **Step 6: Register the default authentication class**

In `backend/config/settings/base.py`, add to the `REST_FRAMEWORK` dict:

```python
    "DEFAULT_AUTHENTICATION_CLASSES": ["api.v1.authentication.CookieJWTAuthentication"],
```

- [ ] **Step 7: Run the migration for the blacklist app**

```bash
docker compose run --rm backend python manage.py migrate
```

Expected: `token_blacklist` migrations applied.

- [ ] **Step 8: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest api/v1/tests/test_authentication.py -v
```

Expected: 5 passed.

- [ ] **Step 9: Document the new environment variables**

In `.env.example`, add after the `# --- Email ---` block:

```bash
# --- Session tokens and auth cookies ----------------------------------------
# Access tokens are short-lived; refresh tokens are long-lived, rotate on every
# use, and the previous one is blacklisted so logout genuinely revokes.
JWT_ACCESS_LIFETIME_MINUTES=15
JWT_REFRESH_LIFETIME_DAYS=14

# Both cookies are httpOnly and set only by the backend.
AUTH_COOKIE_ACCESS_NAME=access
AUTH_COOKIE_REFRESH_NAME=refresh
# The refresh cookie is scoped to the refresh endpoint, so it is not sent with
# ordinary API calls.
AUTH_COOKIE_REFRESH_PATH=/api/v1/auth/refresh/
# AUTH_COOKIE_SECURE must be True anywhere that is not plain-HTTP localhost.
# config/settings/prod.py forces it True regardless of this value.
AUTH_COOKIE_SECURE=False
#
# DEPLOYMENT CONSTRAINT — read before choosing production hostnames.
# SameSite=Lax requires the app and the API to be SAME-SITE, e.g.
# app.example.com and api.example.com. Putting them on different registrable
# domains forces SameSite=None; Secure, which materially weakens CSRF
# protection. Development is unaffected: localhost:5173 and localhost:8000
# differ only by port, and SameSite does not consider ports.
AUTH_COOKIE_SAMESITE=Lax
# Leave AUTH_COOKIE_DOMAIN empty for host-only cookies; set it to the shared
# parent domain (e.g. .example.com) when app and API are separate subdomains.
AUTH_COOKIE_DOMAIN=
```

- [ ] **Step 10: Run the full gate**

```bash
docker compose up -d --build && bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 11: Commit**

```bash
git add backend/api backend/config backend/pyproject.toml .env.example
git commit -m "feat: authenticate from an httpOnly access cookie with rotating refresh tokens"
```

---

### Task 8: Auth endpoints

**Files:**
- Create: `backend/api/v1/throttling.py`
- Create: `backend/api/v1/auth/__init__.py`, `auth/cookies.py`, `auth/csrf.py`,
  `auth/exceptions.py`, `auth/serializers.py`, `auth/views.py`, `auth/urls.py`
- Create: `backend/api/v1/auth/tests/__init__.py`, `auth/tests/conftest.py`,
  `auth/tests/test_auth_endpoints.py`
- Modify: `backend/api/v1/urls.py`, `backend/config/settings/base.py`, `.env.example`

**Interfaces:**
- Consumes: `domains.accounts.services.{register_user, verify_email, resend_verification,
  authenticate, change_password, request_password_reset, reset_password}`,
  `domains.accounts.errors.{EmailAlreadyRegistered, EmailNotVerified, InvalidCredentials,
  InvalidToken}` (Tasks 3–4); `integrations.email.queued.QueuedEmailSender` (Task 5);
  `api.v1.errors.CodedAPIException` (Task 6); `api.v1.authentication.CookieJWTAuthentication`
  and the `AUTH_COOKIE_*` settings (Task 7).
- Produces, all under `/api/v1/auth/`:
  `csrf/` (GET), `register/`, `verify-email/`, `resend-verification/`, `login/`,
  `logout/`, `refresh/`, `me/` (GET), `change-password/`, `forgot-password/`,
  `reset-password/`; plus `api.v1.throttling` throttle classes keyed on IP and on email.

Every view here is an orchestrator. It validates shape, calls one domain service, and
translates the raised domain error into an HTTP status. A view containing an `if` that
decides something about accounts is a defect.

- [ ] **Step 1: Write the failing tests**

Create `backend/api/v1/auth/tests/__init__.py` (empty) and
`backend/api/v1/auth/tests/conftest.py`:

```python
"""Helpers for the auth endpoint tests.

These tests cover only what the domain cannot see: cookie flags, rotation,
blacklisting, CSRF, throttling, and status codes. Registration and reset rules
themselves are proven in domains/accounts/tests/.
"""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any
from unittest import mock

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework.test import APIClient

User = get_user_model()


@pytest.fixture(autouse=True)
def _clear_throttle_state() -> Iterator[None]:
    """DRF throttles live in the cache, which outlives a single test."""
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def client() -> APIClient:
    return APIClient()


@pytest.fixture
def outbox() -> Iterator[mock.MagicMock]:
    """Intercept the Celery enqueue so tests can read the emailed link."""
    with mock.patch("integrations.email.queued.send_email_task") as task:
        yield task


def link_token(outbox: mock.MagicMock, marker: str) -> str:
    """Pull the raw token out of the most recently enqueued message."""
    body: str = outbox.delay.call_args.kwargs["body"]
    return body.split(marker + "?token=")[1].split()[0]


def register(client: APIClient, email: str = "new@example.com", **extra: Any) -> Any:
    payload = {"email": email, "password": "pw-supersecret-12345", **extra}
    return client.post("/api/v1/auth/register/", payload, format="json")


def verified_user(email: str = "a@example.com", password: str = "pw-supersecret-12345") -> Any:
    person = User.objects.create_user(email=email, password=password)
    person.is_active = True
    person.email_verified_at = person.date_joined
    person.save(update_fields=["is_active", "email_verified_at"])
    return person


def login(client: APIClient, email: str = "a@example.com") -> Any:
    return client.post(
        "/api/v1/auth/login/",
        {"email": email, "password": "pw-supersecret-12345"},
        format="json",
    )
```

Create `backend/api/v1/auth/tests/test_auth_endpoints.py`:

```python
"""Endpoint mechanics: cookies, rotation, revocation, CSRF, throttling."""

from __future__ import annotations

from typing import Any
from unittest import mock

import pytest
from django.conf import settings
from rest_framework.test import APIClient

from .conftest import link_token, login, register, verified_user

pytestmark = pytest.mark.django_db


def test_register_creates_the_account(client: APIClient, outbox: mock.MagicMock) -> None:
    response = register(client)

    assert response.status_code == 201
    assert response.json()["email"] == "new@example.com"
    assert response.json()["is_verified"] is False


def test_register_queues_the_verification_email(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    """Mail must leave the request path; a slow provider cannot stall signup."""
    register(client)

    assert outbox.delay.call_count == 1
    assert outbox.delay.call_args.kwargs["to"] == "new@example.com"


def test_register_refuses_a_duplicate_address(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    register(client)
    response = register(client)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_already_registered"


def test_verification_activates_the_account(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    register(client)
    token = link_token(outbox, settings.EMAIL_VERIFICATION_URL)

    response = client.post("/api/v1/auth/verify-email/", {"token": token}, format="json")

    assert response.status_code == 200
    assert response.json()["is_verified"] is True


def test_an_invalid_verification_token_is_refused(client: APIClient) -> None:
    response = client.post("/api/v1/auth/verify-email/", {"token": "nope"}, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_token"


def test_resend_verification_is_silent_about_unknown_addresses(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    response = client.post(
        "/api/v1/auth/resend-verification/", {"email": "ghost@example.com"}, format="json"
    )

    assert response.status_code == 204
    assert outbox.delay.call_count == 0


def test_login_sets_both_cookies_httponly(client: APIClient) -> None:
    verified_user()

    response = login(client)

    assert response.status_code == 200
    access = response.cookies["access"]
    refresh = response.cookies["refresh"]
    assert access["httponly"] is True
    assert refresh["httponly"] is True
    assert access["samesite"] == "Lax"
    assert refresh["samesite"] == "Lax"
    assert access["path"] == "/"
    assert refresh["path"] == settings.AUTH_COOKIE_REFRESH_PATH


def test_the_token_is_not_in_the_response_body(client: APIClient) -> None:
    """If the body carried the token, JavaScript could store it and the
    httpOnly cookie would be decorative."""
    verified_user()

    body: dict[str, Any] = login(client).json()

    assert "access" not in body
    assert "refresh" not in body


def test_login_refuses_an_unverified_account(client: APIClient) -> None:
    from django.contrib.auth import get_user_model

    get_user_model().objects.create_user(email="a@example.com", password="pw-supersecret-12345")

    response = login(client)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "email_not_verified"


def test_login_refuses_a_wrong_password(client: APIClient) -> None:
    verified_user()

    response = client.post(
        "/api/v1/auth/login/", {"email": "a@example.com", "password": "wrong"}, format="json"
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


def test_me_reads_the_access_cookie(client: APIClient) -> None:
    verified_user()
    login(client)

    response = client.get("/api/v1/auth/me/")

    assert response.status_code == 200
    assert response.json()["email"] == "a@example.com"


def test_me_is_anonymous_without_a_cookie(client: APIClient) -> None:
    assert client.get("/api/v1/auth/me/").status_code == 401


def test_refresh_rotates_the_refresh_token(client: APIClient) -> None:
    verified_user()
    login(client)
    original = client.cookies["refresh"].value

    response = client.post("/api/v1/auth/refresh/")

    assert response.status_code == 204
    assert response.cookies["refresh"].value != original, "the refresh token must rotate"
    assert response.cookies["access"].value != ""


def test_a_rotated_refresh_token_cannot_be_replayed(client: APIClient) -> None:
    """Blacklisting on rotation is what makes a stolen token detectable rather
    than silently valid for its full lifetime."""
    verified_user()
    login(client)
    stolen = client.cookies["refresh"].value
    client.post("/api/v1/auth/refresh/")

    client.cookies["refresh"] = stolen
    response = client.post("/api/v1/auth/refresh/")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_logout_clears_the_cookies_and_revokes_the_session(client: APIClient) -> None:
    verified_user()
    login(client)
    old_refresh = client.cookies["refresh"].value

    response = client.post("/api/v1/auth/logout/")

    assert response.status_code == 204
    assert response.cookies["access"].value == ""
    assert response.cookies["refresh"].value == ""

    client.cookies["refresh"] = old_refresh
    assert client.post("/api/v1/auth/refresh/").status_code == 401


def test_an_unsafe_request_without_a_csrf_token_is_rejected() -> None:
    """Both cookies are httpOnly, so the browser attaches them automatically on
    a cross-site form post. CSRF protection is the only thing standing there."""
    verified_user()
    strict = APIClient(enforce_csrf_checks=True)

    response = strict.post(
        "/api/v1/auth/login/",
        {"email": "a@example.com", "password": "pw-supersecret-12345"},
        format="json",
    )

    assert response.status_code == 403


def test_the_csrf_endpoint_issues_the_readable_token_cookie(client: APIClient) -> None:
    response = client.get("/api/v1/auth/csrf/")

    assert response.status_code == 204
    assert response.cookies["csrftoken"].value != ""


def test_change_password_requires_the_current_one(client: APIClient) -> None:
    verified_user()
    login(client)

    response = client.post(
        "/api/v1/auth/change-password/",
        {"current_password": "wrong", "new_password": "pw-anothersecret-1"},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_credentials"


def test_change_password_succeeds_with_the_current_one(client: APIClient) -> None:
    user = verified_user()
    login(client)

    response = client.post(
        "/api/v1/auth/change-password/",
        {"current_password": "pw-supersecret-12345", "new_password": "pw-anothersecret-1"},
        format="json",
    )

    assert response.status_code == 204
    user.refresh_from_db()
    assert user.check_password("pw-anothersecret-1") is True


def test_forgot_password_returns_204_for_an_unknown_address(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    """An endpoint that answers differently for known and unknown addresses is
    an account-enumeration oracle."""
    response = client.post(
        "/api/v1/auth/forgot-password/", {"email": "ghost@example.com"}, format="json"
    )

    assert response.status_code == 204
    assert outbox.delay.call_count == 0


def test_forgot_password_returns_204_for_a_known_address_and_sends_mail(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    verified_user()

    response = client.post(
        "/api/v1/auth/forgot-password/", {"email": "a@example.com"}, format="json"
    )

    assert response.status_code == 204
    assert outbox.delay.call_count == 1


def test_reset_password_sets_the_new_password(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    user = verified_user()
    client.post("/api/v1/auth/forgot-password/", {"email": "a@example.com"}, format="json")
    token = link_token(outbox, settings.PASSWORD_RESET_URL)

    response = client.post(
        "/api/v1/auth/reset-password/",
        {"token": token, "new_password": "pw-anothersecret-1"},
        format="json",
    )

    assert response.status_code == 204
    user.refresh_from_db()
    assert user.check_password("pw-anothersecret-1") is True


def test_login_is_throttled_per_email(client: APIClient) -> None:
    """Unthrottled, this endpoint is an unmetered password oracle."""
    verified_user()

    statuses = [
        client.post(
            "/api/v1/auth/login/",
            {"email": "a@example.com", "password": "wrong"},
            format="json",
        ).status_code
        for _ in range(7)
    ]

    assert 429 in statuses, f"expected a throttled response, saw {statuses}"


def test_forgot_password_is_throttled(client: APIClient, outbox: mock.MagicMock) -> None:
    """Unthrottled, this endpoint is a free email cannon."""
    statuses = [
        client.post(
            "/api/v1/auth/forgot-password/", {"email": "a@example.com"}, format="json"
        ).status_code
        for _ in range(6)
    ]

    assert 429 in statuses, f"expected a throttled response, saw {statuses}"
```

- [ ] **Step 2: Run the tests to verify they fail**

```bash
docker compose run --rm backend pytest api/v1/auth/tests/ -v
```

Expected: collection error — `No module named 'api.v1.auth'`.

- [ ] **Step 3: Write the throttles**

Create `backend/api/v1/throttling.py`:

```python
"""Rate limits for the endpoints an attacker gets paid to hammer.

Two keys, not one. Throttling by IP alone lets a botnet spread a credential
stuffing run across thousands of addresses; throttling by email alone lets one
host walk an address list. Both classes are applied to each endpoint, so a
request must clear both to proceed.

Rates live in REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] so an operator can tune
them without a code change.
"""

from __future__ import annotations

from typing import Any

from rest_framework.request import Request
from rest_framework.throttling import SimpleRateThrottle


class IpThrottle(SimpleRateThrottle):
    """Throttle by client address."""

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        return self.cache_format % {"scope": self.scope, "ident": self.get_ident(request)}


class EmailThrottle(SimpleRateThrottle):
    """Throttle by the email address in the request body.

    A request with no email is not throttled here — it is still covered by the
    paired IP throttle, and a missing email fails validation anyway.
    """

    def get_cache_key(self, request: Request, view: Any) -> str | None:
        data = request.data if isinstance(request.data, dict) else {}
        email = str(data.get("email", "")).strip().lower()
        if not email:
            return None
        return self.cache_format % {"scope": self.scope, "ident": email}


class LoginIpThrottle(IpThrottle):
    scope = "login_ip"


class LoginEmailThrottle(EmailThrottle):
    scope = "login_email"


class RegisterIpThrottle(IpThrottle):
    scope = "register_ip"


class RegisterEmailThrottle(EmailThrottle):
    scope = "register_email"


class PasswordResetIpThrottle(IpThrottle):
    scope = "password_reset_ip"


class PasswordResetEmailThrottle(EmailThrottle):
    scope = "password_reset_email"


class VerificationIpThrottle(IpThrottle):
    scope = "verification_ip"


class VerificationEmailThrottle(EmailThrottle):
    scope = "verification_email"
```

- [ ] **Step 4: Write the CSRF base view**

Create `backend/api/v1/auth/__init__.py` (empty) and
`backend/api/v1/auth/csrf.py`:

```python
"""CSRF enforcement for cookie-authenticated endpoints.

DRF's APIView.as_view() is wrapped in csrf_exempt, which is correct for header
tokens and wrong for cookie sessions: the browser attaches an httpOnly cookie to
a cross-site request whether or not the page that triggered it is ours. Applying
csrf_protect to dispatch puts the check back exactly where it was removed.

Every unsafe endpoint in api/v1/auth/ inherits from CsrfProtectedAPIView. A view
that inherits plain APIView instead is a hole, not a shortcut.
"""

from __future__ import annotations

from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from rest_framework.views import APIView


@method_decorator(csrf_protect, name="dispatch")
class CsrfProtectedAPIView(APIView):
    """An APIView whose unsafe methods require a valid X-CSRFToken header."""
```

- [ ] **Step 5: Write the cookie helpers**

Create `backend/api/v1/auth/cookies.py`:

```python
"""Setting and clearing the session cookies.

One module owns every cookie attribute, so a flag cannot be right on login and
wrong on refresh. Nothing outside api/v1/auth/ writes these cookies.
"""

from __future__ import annotations

from django.conf import settings
from rest_framework.response import Response


def set_auth_cookies(response: Response, *, access: str, refresh: str) -> Response:
    """Attach both session cookies.

    httpOnly on both: JavaScript must not be able to read a token, which is the
    whole reason this application pays the CSRF cost.
    """
    response.set_cookie(
        settings.AUTH_COOKIE_ACCESS_NAME,
        access,
        max_age=int(settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"].total_seconds()),
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        domain=settings.AUTH_COOKIE_DOMAIN or None,
        path="/",
    )
    response.set_cookie(
        settings.AUTH_COOKIE_REFRESH_NAME,
        refresh,
        max_age=int(settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"].total_seconds()),
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        domain=settings.AUTH_COOKIE_DOMAIN or None,
        # Path-scoped, so the long-lived credential is not attached to every
        # ordinary API call.
        path=settings.AUTH_COOKIE_REFRESH_PATH,
    )
    return response


def clear_auth_cookies(response: Response) -> Response:
    """Remove both cookies, matching the path each was set with.

    A delete that omits the path silently fails to remove a path-scoped cookie,
    which is how "logout did not log me out" bugs happen.
    """
    response.delete_cookie(
        settings.AUTH_COOKIE_ACCESS_NAME,
        path="/",
        domain=settings.AUTH_COOKIE_DOMAIN or None,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )
    response.delete_cookie(
        settings.AUTH_COOKIE_REFRESH_NAME,
        path=settings.AUTH_COOKIE_REFRESH_PATH,
        domain=settings.AUTH_COOKIE_DOMAIN or None,
        samesite=settings.AUTH_COOKIE_SAMESITE,
    )
    return response
```

- [ ] **Step 6: Write the HTTP translations of the domain errors**

Create `backend/api/v1/auth/exceptions.py`:

```python
"""Domain failures, expressed as HTTP.

The domain raises AccountsError subclasses and knows nothing about status
codes. This module is the entire mapping, in one place, so the choice of code
for each failure is reviewable rather than scattered across views.
"""

from __future__ import annotations

from rest_framework import status

from api.v1.errors import CodedAPIException


class EmailAlreadyRegisteredError(CodedAPIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "That email address is already registered."
    default_code = "email_already_registered"


class InvalidTokenError(CodedAPIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "That link is invalid, expired, or has already been used."
    default_code = "invalid_token"


class InvalidCredentialsError(CodedAPIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "Invalid email or password."
    default_code = "invalid_credentials"


class EmailNotVerifiedError(CodedAPIException):
    # 403, not 401: the credentials were correct. Retrying them will not help;
    # the user needs to be told to check their inbox.
    status_code = status.HTTP_403_FORBIDDEN
    default_detail = "Confirm your email address before signing in."
    default_code = "email_not_verified"


class InvalidRefreshTokenError(CodedAPIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_detail = "That session has expired. Sign in again."
    default_code = "invalid_token"


class WrongCurrentPasswordError(CodedAPIException):
    # 400, not 401: the caller's session is valid. Only the field they typed is
    # wrong, and a 401 would send the frontend off to refresh its tokens over a
    # form validation failure.
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "Current password is incorrect."
    default_code = "invalid_credentials"
```

- [ ] **Step 7: Write the serializers**

Create `backend/api/v1/auth/serializers.py`:

```python
"""Wire shapes for the auth endpoints. These validate format, never policy.

Password strength is validated with Django's configured validators rather than
a hand-rolled rule here, so a product changes AUTH_PASSWORD_VALIDATORS and every
entry point follows.
"""

from __future__ import annotations

from typing import Any

from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers


def _validate_password_strength(value: str) -> str:
    try:
        validate_password(value)
    except DjangoValidationError as exc:
        raise serializers.ValidationError(list(exc.messages)) from exc
    return value


class UserSerializer(serializers.Serializer):
    """The public shape of the current user."""

    id = serializers.IntegerField(read_only=True)
    email = serializers.EmailField(read_only=True)
    is_verified = serializers.BooleanField(read_only=True)
    date_joined = serializers.DateTimeField(read_only=True)


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, validators=[_validate_password_strength])


class EmailSerializer(serializers.Serializer):
    email = serializers.EmailField()


class TokenSerializer(serializers.Serializer):
    token = serializers.CharField()


class LoginSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(
        write_only=True, validators=[_validate_password_strength]
    )


class ResetPasswordSerializer(serializers.Serializer):
    token = serializers.CharField()
    new_password = serializers.CharField(
        write_only=True, validators=[_validate_password_strength]
    )


def user_payload(user: Any) -> dict[str, Any]:
    """Serialise a domain User for the wire."""
    return dict(
        UserSerializer(
            {
                "id": user.pk,
                "email": user.email,
                "is_verified": user.is_verified,
                "date_joined": user.date_joined,
            }
        ).data
    )
```

- [ ] **Step 8: Write the views**

Create `backend/api/v1/auth/views.py`:

```python
"""Auth endpoints.

Each view does four things and nothing else: validate the payload's shape, call
one domain service, translate a domain error to HTTP, and manage cookies. There
is no account rule in this file — every one of them lives in
domains/accounts/services.py and is unit-tested there with fakes.
"""

from __future__ import annotations

import logging

from django.conf import settings
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from domains.accounts import services
from domains.accounts.errors import (
    EmailAlreadyRegistered,
    EmailNotVerified,
    InvalidCredentials,
    InvalidToken,
)
from integrations.email.queued import QueuedEmailSender

from ..throttling import (
    LoginEmailThrottle,
    LoginIpThrottle,
    PasswordResetEmailThrottle,
    PasswordResetIpThrottle,
    RegisterEmailThrottle,
    RegisterIpThrottle,
    VerificationEmailThrottle,
    VerificationIpThrottle,
)
from .cookies import clear_auth_cookies, set_auth_cookies
from .csrf import CsrfProtectedAPIView
from .exceptions import (
    EmailAlreadyRegisteredError,
    EmailNotVerifiedError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    InvalidTokenError,
    WrongCurrentPasswordError,
)
from .serializers import (
    ChangePasswordSerializer,
    EmailSerializer,
    LoginSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    TokenSerializer,
    user_payload,
)

logger = logging.getLogger(__name__)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfTokenView(APIView):
    """Issue the readable csrftoken cookie the frontend echoes as X-CSRFToken.

    Django only sets that cookie when a view asks for the token, so without this
    endpoint a first-visit login has nothing to send and is rejected.
    """

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []

    def get(self, request: Request) -> Response:
        return Response(status=status.HTTP_204_NO_CONTENT)


class RegisterView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [RegisterIpThrottle, RegisterEmailThrottle]

    def post(self, request: Request) -> Response:
        payload = RegisterSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            user = services.register_user(
                email=payload.validated_data["email"],
                password=payload.validated_data["password"],
                send_email=QueuedEmailSender(),
                now=timezone.now(),
                verification_url=settings.EMAIL_VERIFICATION_URL,
            )
        except EmailAlreadyRegistered as exc:
            raise EmailAlreadyRegisteredError from exc
        return Response(user_payload(user), status=status.HTTP_201_CREATED)


class VerifyEmailView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [VerificationIpThrottle]

    def post(self, request: Request) -> Response:
        payload = TokenSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            user = services.verify_email(
                raw_token=payload.validated_data["token"], now=timezone.now()
            )
        except InvalidToken as exc:
            raise InvalidTokenError from exc
        return Response(user_payload(user))


class ResendVerificationView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [VerificationIpThrottle, VerificationEmailThrottle]

    def post(self, request: Request) -> Response:
        payload = EmailSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        services.resend_verification(
            email=payload.validated_data["email"],
            send_email=QueuedEmailSender(),
            now=timezone.now(),
            verification_url=settings.EMAIL_VERIFICATION_URL,
        )
        # Always 204. Any other answer tells the caller whether the address is
        # registered and unverified.
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [LoginIpThrottle, LoginEmailThrottle]

    def post(self, request: Request) -> Response:
        payload = LoginSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        email = payload.validated_data["email"]
        try:
            user = services.authenticate(
                email=email, password=payload.validated_data["password"]
            )
        except EmailNotVerified as exc:
            raise EmailNotVerifiedError from exc
        except InvalidCredentials as exc:
            # Enough context to alert on a credential-stuffing run, and never
            # the attempted password.
            logger.warning(
                "failed login: email=%s ip=%s", email, request.META.get("REMOTE_ADDR")
            )
            raise InvalidCredentialsError from exc

        refresh = RefreshToken.for_user(user)
        response = Response(user_payload(user))
        # The tokens go in cookies only. Returning them in the body would let
        # JavaScript store them and defeat the httpOnly choice entirely.
        return set_auth_cookies(response, access=str(refresh.access_token), refresh=str(refresh))


class LogoutView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH_NAME)
        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                # Already expired or blacklisted. Logging out twice is not an
                # error, and the cookies still need clearing.
                logger.info("logout presented a refresh token that was already invalid")
        return clear_auth_cookies(Response(status=status.HTTP_204_NO_CONTENT))


class RefreshView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []

    def post(self, request: Request) -> Response:
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH_NAME)
        if not raw:
            raise InvalidRefreshTokenError

        # simplejwt's own serializer performs the rotation and blacklisting
        # configured in SIMPLE_JWT, so that policy is expressed once, in
        # settings, rather than reimplemented here.
        serializer = TokenRefreshSerializer(data={"refresh": raw})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidRefreshTokenError from exc

        response = Response(status=status.HTTP_204_NO_CONTENT)
        return set_auth_cookies(
            response,
            access=serializer.validated_data["access"],
            refresh=serializer.validated_data["refresh"],
        )


class MeView(APIView):
    """The current user. Safe method only, so no CSRF token is required."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        return Response(user_payload(request.user))


class ChangePasswordView(CsrfProtectedAPIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        payload = ChangePasswordSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            services.change_password(
                user=request.user,
                current_password=payload.validated_data["current_password"],
                new_password=payload.validated_data["new_password"],
            )
        except InvalidCredentials as exc:
            # 400, not 401: the caller is authenticated. Their session is fine;
            # the field they typed is wrong. A 401 here would make the frontend
            # attempt a token refresh for a form validation failure.
            raise WrongCurrentPasswordError from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


class ForgotPasswordView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [PasswordResetIpThrottle, PasswordResetEmailThrottle]

    def post(self, request: Request) -> Response:
        payload = EmailSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        services.request_password_reset(
            email=payload.validated_data["email"],
            send_email=QueuedEmailSender(),
            now=timezone.now(),
            reset_url=settings.PASSWORD_RESET_URL,
        )
        # Always 204, for known and unknown addresses alike.
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResetPasswordView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [PasswordResetIpThrottle]

    def post(self, request: Request) -> Response:
        payload = ResetPasswordSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            services.reset_password(
                raw_token=payload.validated_data["token"],
                new_password=payload.validated_data["new_password"],
                now=timezone.now(),
            )
        except InvalidToken as exc:
            raise InvalidTokenError from exc
        # The cookies are cleared so the reset ends any session held on this
        # device with the old password.
        return clear_auth_cookies(Response(status=status.HTTP_204_NO_CONTENT))
```

- [ ] **Step 9: Write the URLs**

Create `backend/api/v1/auth/urls.py`:

```python
from django.urls import path

from .views import (
    ChangePasswordView,
    CsrfTokenView,
    ForgotPasswordView,
    LoginView,
    LogoutView,
    MeView,
    RefreshView,
    RegisterView,
    ResendVerificationView,
    ResetPasswordView,
    VerifyEmailView,
)

urlpatterns = [
    path("csrf/", CsrfTokenView.as_view(), name="csrf"),
    path("register/", RegisterView.as_view(), name="register"),
    path("verify-email/", VerifyEmailView.as_view(), name="verify-email"),
    path("resend-verification/", ResendVerificationView.as_view(), name="resend-verification"),
    path("login/", LoginView.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    # This path must match AUTH_COOKIE_REFRESH_PATH, or the browser will not
    # attach the refresh cookie to the one request that needs it.
    path("refresh/", RefreshView.as_view(), name="refresh"),
    path("me/", MeView.as_view(), name="me"),
    path("change-password/", ChangePasswordView.as_view(), name="change-password"),
    path("forgot-password/", ForgotPasswordView.as_view(), name="forgot-password"),
    path("reset-password/", ResetPasswordView.as_view(), name="reset-password"),
]
```

Replace `backend/api/v1/urls.py` with:

```python
from django.urls import include, path

from .views import HealthView

app_name = "v1"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("auth/", include("api.v1.auth.urls")),
]
```

- [ ] **Step 10: Add the throttle rates and the frontend link settings**

In `backend/config/settings/base.py`, add to the `REST_FRAMEWORK` dict:

```python
    # No DEFAULT_THROTTLE_CLASSES: throttling is opted into per view, because a
    # blanket throttle on every endpoint is the kind of default that gets
    # removed wholesale the first time it inconveniences someone.
    "DEFAULT_THROTTLE_RATES": {
        "login_ip": "20/min",
        "login_email": "5/min",
        "register_ip": "10/hour",
        "register_email": "3/hour",
        "password_reset_ip": "10/hour",
        "password_reset_email": "3/hour",
        "verification_ip": "20/hour",
        "verification_email": "5/hour",
    },
```

Then add below the `AUTH_COOKIE_*` block:

```python
# --- Links emailed to users -------------------------------------------------
# These point at the React app, not the API: the user clicks into a screen that
# then posts the token back here.
PUBLIC_APP_URL = env("PUBLIC_APP_URL", default="http://localhost:5173")
EMAIL_VERIFICATION_URL = env("EMAIL_VERIFICATION_URL", default=f"{PUBLIC_APP_URL}/verify")
PASSWORD_RESET_URL = env("PASSWORD_RESET_URL", default=f"{PUBLIC_APP_URL}/reset-password")

# Origins trusted to submit unsafe requests. Django checks this before the CSRF
# token, so a missing entry rejects every POST with a bare 403 and no clue why.
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=CORS_ALLOWED_ORIGINS)
CORS_ALLOW_CREDENTIALS = True
```

In `.env.example`, add after the auth cookie block:

```bash
# --- Links emailed to users -------------------------------------------------
# Where verification and reset links point. These are React app routes; the app
# posts the token back to the API. Defaults are derived from PUBLIC_APP_URL.
EMAIL_VERIFICATION_URL=http://localhost:5173/verify
PASSWORD_RESET_URL=http://localhost:5173/reset-password

# Origins allowed to send unsafe (POST/PUT/PATCH/DELETE) requests. Must include
# the app origin with scheme, or every login is rejected with a bare 403.
CSRF_TRUSTED_ORIGINS=http://localhost:5173,http://localhost:4321
```

- [ ] **Step 11: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest api/v1/auth/tests/ -v
```

Expected: 23 passed.

- [ ] **Step 12: Confirm the endpoints appear in the schema**

```bash
docker compose exec backend python manage.py spectacular --file /dev/null
```

Expected: no errors. Warnings about unresolved serializers on 204 responses are
acceptable; an error is not.

- [ ] **Step 13: Run the full gate**

```bash
docker compose up -d --build && bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 14: Commit**

```bash
git add backend/api backend/config/settings/base.py .env.example
git commit -m "feat: add cookie-session auth endpoints with CSRF and throttling"
```

---

### Task 9: Enforce the provider boundary as a test

**Files:**
- Modify: `backend/pyproject.toml`, `backend/tests/test_architecture.py`, `AGENTS.md`

**Interfaces:**
- Consumes: the `[tool.importlinter]` contracts and
  `tests.test_architecture.FORBIDDEN_MODULE_PREFIXES` from Phase 1.
- Produces: `tests.test_architecture.scan_for_forbidden_imports(root: Path) -> list[str]`
  — extracted so the checker can be pointed at a fixture tree and proven to detect a
  violation, rather than merely observed to exit 0.

`sprint_history.md` records the Phase 1 lesson plainly: a tool that runs and exits 0 is
not the same as a tool that checked anything. This task closes it while the first real
providers (simplejwt, Django mail, Celery) are in the tree to be caught.

- [ ] **Step 1: Write the failing tests**

Replace the tail of `backend/tests/test_architecture.py` — everything from the
`FORBIDDEN_MODULE_PREFIXES` assignment onward — with the following, and add
`import shutil` and `import textwrap` beside the existing imports:

```python
# Django's request/delivery layer (django.http, django.shortcuts, django.views,
# django.urls, django.template) plus rest_framework, must never be imported from
# domains/. domains/ IS allowed to import plain `django` (e.g. `django.db` for
# the ORM, since Phase 2 puts domain models at domains/<name>/models.py) — only
# the delivery-facing subpackages are off limits.
#
# The vendor-SDK entries below implement AGENTS.md's provider boundary rule:
# business logic imports provider *interfaces* (domains/<name>/ports.py), never
# a concrete provider. django.core.mail and smtplib are how mail actually
# leaves; jwt and rest_framework_simplejwt are how sessions are actually
# represented. Both are delivery and infrastructure concerns, and both have to
# stay swappable without editing a domain module.
FORBIDDEN_MODULE_PREFIXES = (
    "django.http",
    "django.shortcuts",
    "django.views",
    "django.urls",
    "django.template",
    "django.core.mail",
    "rest_framework",
    "rest_framework_simplejwt",
    "jwt",
    "smtplib",
)

DOMAINS_ROOT = BACKEND_ROOT / "domains"


def _is_forbidden(module_name: str) -> bool:
    return any(
        module_name == prefix or module_name.startswith(prefix + ".")
        for prefix in FORBIDDEN_MODULE_PREFIXES
    )


def scan_for_forbidden_imports(root: Path) -> list[str]:
    """Return one description per forbidden import found beneath `root`.

    Extracted from the test body so the checker itself can be exercised against
    a fixture tree containing a known violation. Phase 1's lesson was that a
    tool which runs and exits 0 is not the same as a tool that checked
    anything; this is the seam that lets us prove which one this is.

    Implemented via `ast` parsing (not substring search) so that the word
    "django" appearing in a docstring/comment doesn't false-positive, and so
    that aliased imports (`import django.http as h`) don't false-negative.
    """
    violations: list[str] = []

    for path in sorted(root.rglob("*.py")):
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source, filename=str(path))

        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    if _is_forbidden(alias.name):
                        violations.append(
                            f"{path.name}:{node.lineno}: "
                            f"imports forbidden module '{alias.name}'"
                        )
            elif isinstance(node, ast.ImportFrom):
                # Relative imports (`from . import x`) have module=None; they
                # cannot refer to an external package, so skip them.
                if node.module is not None and _is_forbidden(node.module):
                    violations.append(
                        f"{path.name}:{node.lineno}: "
                        f"imports forbidden module '{node.module}'"
                    )

    return violations


def test_domains_do_not_import_delivery_or_vendor_sdks() -> None:
    """domains/ must stay free of Django's request layer and of vendor SDKs.

    import-linter (see test_import_contracts_hold above) cannot express the
    subpackage half of this rule: it rejects `django.http` and
    `django.core.mail` as forbidden modules with "subpackages of external
    packages are not valid", because its "forbidden" contract type only
    understands first-party subpackages. So import-linter enforces the coarser,
    top-level prohibitions (api, tasks, integrations, rest_framework,
    rest_framework_simplejwt, jwt, celery) and this test picks up exactly the
    gap.
    """
    violations = scan_for_forbidden_imports(DOMAINS_ROOT)

    assert not violations, (
        "domains/ must not import Django's request/delivery layer, "
        "rest_framework, or a vendor SDK (the ORM and other plain `django.*` "
        "imports remain allowed). Business logic imports the port declared in "
        "domains/<name>/ports.py; the provider lives in integrations/. "
        "Offending import(s):\n\n" + "\n".join(violations)
    )


def test_the_forbidden_import_scan_detects_a_real_violation(tmp_path: Path) -> None:
    """Prove the scanner bites, using a fixture tree rather than the real one.

    Without this, `test_domains_do_not_import_delivery_or_vendor_sdks` passing
    is equally consistent with the scanner being correct and with it silently
    scanning nothing.
    """
    (tmp_path / "clean.py").write_text("from django.db import models\n", encoding="utf-8")
    (tmp_path / "violating.py").write_text(
        textwrap.dedent(
            """
            import smtplib
            import rest_framework_simplejwt.tokens as tokens
            from django.core.mail import send_mail
            """
        ).lstrip(),
        encoding="utf-8",
    )

    violations = scan_for_forbidden_imports(tmp_path)

    assert len(violations) == 3, violations
    assert any("smtplib" in v for v in violations)
    assert any("rest_framework_simplejwt" in v for v in violations)
    assert any("django.core.mail" in v for v in violations)
    assert all("clean.py" not in v for v in violations), (
        "django.db is the domain's own ORM and must not be flagged"
    )


def test_the_import_contract_actually_fails_on_a_violation() -> None:
    """Prove `lint-imports` bites too, by planting a violation and removing it.

    The file is written into domains/ because import-linter's contracts are
    declared against the real root packages and cannot be redirected at a
    fixture directory. It is removed in a finally block; if this test ever
    leaves `_boundary_probe.py` behind, delete it — it is not source.
    """
    probe = DOMAINS_ROOT / "_boundary_probe.py"
    probe.write_text("import rest_framework_simplejwt\n", encoding="utf-8")
    try:
        result = subprocess.run(
            ["lint-imports"],
            cwd=BACKEND_ROOT,
            capture_output=True,
            text=True,
        )
    finally:
        probe.unlink(missing_ok=True)
        shutil.rmtree(DOMAINS_ROOT / "__pycache__", ignore_errors=True)

    assert result.returncode != 0, (
        "lint-imports reported success while domains/ imported a vendor SDK. "
        "The contract in backend/pyproject.toml is not covering what it claims "
        f"to.\n\n{result.stdout}\n{result.stderr}"
    )
```

- [ ] **Step 2: Run the tests to verify they fail**

```bash
docker compose run --rm backend pytest tests/test_architecture.py -v
```

Expected: `test_the_import_contract_actually_fails_on_a_violation` fails with
"lint-imports reported success while domains/ imported a vendor SDK" — the
`forbidden` contract does not yet list `rest_framework_simplejwt`. The other
three pass.

- [ ] **Step 3: Extend the import-linter contract**

In `backend/pyproject.toml`, replace the two comment-and-contract blocks at the end
of the file with:

```toml
# --- Architectural boundaries. Enforced by backend/tests/test_architecture.py,
# --- which also proves the checks catch a planted violation.
[tool.importlinter]
root_packages = ["domains", "api", "integrations", "config", "tasks"]
include_external_packages = true

[[tool.importlinter.contracts]]
name = "Domains must not depend on delivery, infrastructure, or vendor SDKs"
type = "forbidden"
source_modules = ["domains"]
forbidden_modules = [
    "api",
    "tasks",
    "integrations",
    "rest_framework",
    # The provider boundary from AGENTS.md, made executable. Business logic
    # imports the port in domains/<name>/ports.py; the SDK stays in
    # integrations/ or the delivery layer. Subpackage-level prohibitions
    # (django.core.mail, smtplib) cannot be expressed here — import-linter
    # rejects subpackages of external packages — so they are covered by
    # test_domains_do_not_import_delivery_or_vendor_sdks instead.
    "rest_framework_simplejwt",
    "jwt",
    "celery",
]

[[tool.importlinter.contracts]]
name = "Layers are ordered: delivery above domains"
type = "layers"
layers = ["api | tasks", "domains"]
```

- [ ] **Step 4: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest tests/test_architecture.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Confirm nothing already in the tree violates the new contract**

```bash
docker compose run --rm backend lint-imports
```

Expected: `Contracts: 2 kept, 0 broken.` If `domains/accounts` is reported as
importing `celery`, the fix is to move that import into `tasks/` or
`integrations/` — never to relax the contract.

- [ ] **Step 6: Update AGENTS.md**

In `AGENTS.md`, under "The provider boundary rule", replace the paragraph
beginning "**This rule is not yet automatically enforced.**" with:

```markdown
**This rule is enforced, and the enforcement is itself tested.** Two mechanisms cover it,
because neither is sufficient alone:

- `backend/pyproject.toml`'s import-linter `forbidden` contract blocks top-level vendor
  packages (`rest_framework`, `rest_framework_simplejwt`, `jwt`, `celery`) and the
  first-party layers (`api`, `tasks`, `integrations`).
- `backend/tests/test_architecture.py` blocks the subpackage-level cases import-linter
  cannot express — `django.http`, `django.core.mail`, `smtplib` and the rest — by parsing
  every file under `backend/domains/` with `ast`.

Both checks have a companion test that plants a deliberate violation and asserts the check
fails, so a green suite is now evidence that something was actually checked. Adding a new
provider means adding its top-level package to the contract in the same commit.
```

- [ ] **Step 7: Run the full gate**

```bash
docker compose up -d && bash scripts/test.sh
```

Expected: `All checks passed.` Confirm no `backend/domains/_boundary_probe.py`
remains:

```bash
git status --short
```

Expected: only the three intended modifications.

- [ ] **Step 8: Commit**

```bash
git add backend/pyproject.toml backend/tests/test_architecture.py AGENTS.md
git commit -m "test: enforce the provider boundary and prove the check catches violations"
```

---

## Part B — Organizations and RBAC

### Task 10: Organization, membership, and role models

**Files:**
- Create: `backend/domains/organizations/__init__.py`, `apps.py`, `models.py`, `errors.py`,
  `tests/__init__.py`, `tests/test_models.py`
- Modify: `backend/config/settings/base.py`

**Interfaces:**
- Consumes: `settings.AUTH_USER_MODEL` from Task 1. The user is referenced by setting
  string, never by importing `domains.accounts.models.User`, so tenancy does not
  hard-wire itself to one identity implementation.
- Produces:
  - `models.Organization` — `name`, `slug` (unique), `created_at`
  - `models.Role` — `organization`, `name`, `is_system`, `description`,
    unique `(organization, name)`
  - `models.RolePermission` — `role`, `permission`, unique `(role, permission)`
  - `models.Membership` — `user`, `organization`, `role`, `status`
    (`Membership.Status.INVITED` | `Membership.Status.ACTIVE`), `joined_at`,
    unique `(user, organization)`
  - `models.Invitation` — `organization`, `email`, `role`, `token_hash`, `expires_at`,
    `accepted_at`, `invited_by`, `created_at`
  - `errors.OrganizationsError` and subclasses `LastOwnerRemoval`,
    `SystemRoleImmutable`, `RoleInUse`, `NotAMember`, `AlreadyAMember`,
    `InvalidInvitation`

This task is data only. Every rule that governs these rows — last-owner protection,
system-role immutability, invitation conversion — lands in Tasks 12 and 13 as domain
services, not as model `save()` overrides, because a rule buried in `save()` is
invisible to the reader of the workflow that triggers it.

- [ ] **Step 1: Write the failing test**

Create `backend/domains/organizations/tests/__init__.py` (empty) and
`backend/domains/organizations/tests/test_models.py`:

```python
"""The tenancy models' own invariants, independent of any workflow.

These assert the database constraints specifically, because a uniqueness rule
enforced only in Python is a rule that a management command, a data import, or a
second web worker can walk straight through.
"""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from domains.organizations.models import (
    Invitation,
    Membership,
    Organization,
    Role,
    RolePermission,
)

pytestmark = pytest.mark.django_db

User = get_user_model()

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def org() -> Organization:
    return Organization.objects.create(name="Acme", slug="acme", created_at=T0)


@pytest.fixture
def role(org: Organization) -> Role:
    return Role.objects.create(organization=org, name="Owner", is_system=True)


def test_slug_is_unique_across_organizations(org: Organization) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Organization.objects.create(name="Acme Two", slug="acme", created_at=T0)


def test_role_name_is_unique_within_an_organization(org: Organization, role: Role) -> None:
    with pytest.raises(IntegrityError), transaction.atomic():
        Role.objects.create(organization=org, name="Owner")


def test_role_name_may_repeat_across_organizations(role: Role) -> None:
    other = Organization.objects.create(name="Globex", slug="globex", created_at=T0)
    Role.objects.create(organization=other, name="Owner", is_system=True)
    assert Role.objects.filter(name="Owner").count() == 2


def test_a_permission_is_granted_to_a_role_only_once(role: Role) -> None:
    RolePermission.objects.create(role=role, permission="org.view")
    with pytest.raises(IntegrityError), transaction.atomic():
        RolePermission.objects.create(role=role, permission="org.view")


def test_a_user_has_at_most_one_membership_per_organization(
    org: Organization, role: Role
) -> None:
    user = User.objects.create_user(email="a@example.com", password="pw-12345")
    Membership.objects.create(user=user, organization=org, role=role)
    with pytest.raises(IntegrityError), transaction.atomic():
        Membership.objects.create(user=user, organization=org, role=role)


def test_membership_starts_invited_and_unjoined(org: Organization, role: Role) -> None:
    user = User.objects.create_user(email="b@example.com", password="pw-12345")
    membership = Membership.objects.create(user=user, organization=org, role=role)
    assert membership.status == Membership.Status.INVITED
    assert membership.joined_at is None, "joined_at records acceptance, not creation"


def test_invitation_token_hash_is_unique(org: Organization, role: Role) -> None:
    Invitation.objects.create(
        organization=org,
        email="c@example.com",
        role=role,
        token_hash="a" * 64,
        expires_at=T0,
    )
    with pytest.raises(IntegrityError), transaction.atomic():
        Invitation.objects.create(
            organization=org,
            email="d@example.com",
            role=role,
            token_hash="a" * 64,
            expires_at=T0,
        )


def test_invitation_survives_the_departure_of_its_inviter(
    org: Organization, role: Role
) -> None:
    inviter = User.objects.create_user(email="boss@example.com", password="pw-12345")
    invitation = Invitation.objects.create(
        organization=org,
        email="e@example.com",
        role=role,
        token_hash="b" * 64,
        expires_at=T0,
        invited_by=inviter,
    )
    inviter.delete()
    invitation.refresh_from_db()
    assert invitation.invited_by is None, "deleting the inviter must not void the invite"
```

- [ ] **Step 2: Run the test to verify it fails**

```bash
docker compose run --rm backend pytest domains/organizations/tests/test_models.py -v
```

Expected: collection error — `ModuleNotFoundError: No module named 'domains.organizations'`.

- [ ] **Step 3: Write the app config**

Create `backend/domains/organizations/__init__.py` (empty) and
`backend/domains/organizations/apps.py`:

```python
from django.apps import AppConfig


class OrganizationsConfig(AppConfig):
    """The organizations domain is also a Django app, because it owns models.

    The label is short (`organizations`, not `domains_organizations`) so table
    names and migration paths read naturally, matching the accounts app.
    """

    name = "domains.organizations"
    label = "organizations"
    default_auto_field = "django.db.models.BigAutoField"
```

- [ ] **Step 4: Write the errors**

Create `backend/domains/organizations/errors.py`:

```python
"""Domain exceptions.

Services raise these; the delivery layer translates them to HTTP responses. The
domain never raises an HTTP exception itself, which is what lets these same
rules hold when the caller is a management command or the Django admin.
"""


class OrganizationsError(Exception):
    """Base class for every organizations domain failure."""


class LastOwnerRemoval(OrganizationsError):
    """Refused: the organization would be left with no active Owner."""


class SystemRoleImmutable(OrganizationsError):
    """Refused: seeded roles cannot be edited or deleted."""


class RoleInUse(OrganizationsError):
    """Refused: the role is still assigned to at least one member."""


class NotAMember(OrganizationsError):
    """The user has no membership in this organization."""


class AlreadyAMember(OrganizationsError):
    """The user already has an active membership in this organization."""


class InvalidInvitation(OrganizationsError):
    """Unknown, expired, revoked, already-accepted, or mis-addressed invitation."""
```

- [ ] **Step 5: Write the models**

Create `backend/domains/organizations/models.py`:

```python
"""Tenancy data: who belongs where, and what a role means there.

Roles and their permission grants are rows rather than code so an administrator
can invent a role without a deploy. The permission *strings* those rows may
reference stay code-declared, in domains/access/catalogue.py — data decides who
holds a permission, code decides which permissions exist at all.

This module imports django.db, django.conf, and django.utils. It must not import
django.http, django.shortcuts, django.views, django.urls, django.template,
rest_framework, api, tasks, or integrations. See backend/tests/test_architecture.py.

The user is referenced through settings.AUTH_USER_MODEL rather than by importing
domains.accounts.models.User, so tenancy stays decoupled from the identity
implementation and this app can be reused against a different user model.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone


class Organization(models.Model):
    """A tenant. Phase 3 attaches subscriptions and entitlements here."""

    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=200, unique=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name


class Role(models.Model):
    """A named bundle of permissions, scoped to one organization.

    `is_system` marks the three roles seeded at creation. They are immutable
    (enforced in services, not here) because an administrator who strips Owner of
    `org.manage` locks every human out of the organization permanently.
    """

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="roles",
    )
    name = models.CharField(max_length=100)
    is_system = models.BooleanField(default=False)
    description = models.TextField(blank=True, default="")

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name"],
                name="uniq_role_name_per_organization",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization.slug}:{self.name}"


class RolePermission(models.Model):
    """A single grant.

    One row per permission rather than a JSON list, so grants are queryable and
    joinable — "which roles can delete an organization" is a query, not a scan.
    """

    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="permissions")
    permission = models.CharField(max_length=100)

    class Meta:
        ordering = ["permission"]
        constraints = [
            models.UniqueConstraint(
                fields=["role", "permission"],
                name="uniq_permission_per_role",
            ),
        ]

    def __str__(self) -> str:
        return self.permission


class Membership(models.Model):
    """A user's place in an organization, and the role they hold there.

    An invited member has a row but no permissions: permission resolution
    considers only ACTIVE memberships, so an unaccepted invitation grants
    nothing.
    """

    class Status(models.TextChoices):
        INVITED = "invited", "Invited"
        ACTIVE = "active", "Active"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="memberships",
    )
    # PROTECT, not CASCADE: deleting a role must never silently delete the people
    # who held it. Services refuse to delete a role that is still in use.
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name="memberships")
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.INVITED,
    )
    joined_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["organization_id", "user_id"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "organization"],
                name="uniq_membership_per_user_and_organization",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.user_id} in {self.organization.slug}"


class Invitation(models.Model):
    """An outstanding invitation, keyed on an email address.

    This deliberately does not subclass domains.accounts.models.TokenBase.
    TokenBase is keyed on a User foreign key, and the entire point of an
    invitation is that the recipient may not have an account yet. It reuses the
    *hashing* — domains.accounts.tokens.hash_token — not the model, so there is
    still exactly one audited hashing implementation in the codebase.

    Only the hash is stored, so a database read cannot yield a live join link.
    """

    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        related_name="invitations",
    )
    email = models.EmailField()
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name="invitations")
    token_hash = models.CharField(max_length=64, unique=True, db_index=True)
    expires_at = models.DateTimeField()
    accepted_at = models.DateTimeField(null=True, blank=True)
    # SET_NULL: an inviter who leaves must not take pending invitations with them.
    invited_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sent_invitations",
    )
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.email} -> {self.organization.slug}"
```

- [ ] **Step 6: Register the app**

In `backend/config/settings/base.py`, add to `INSTALLED_APPS` immediately after
`"domains.accounts",`:

```python
    "domains.organizations",
```

- [ ] **Step 7: Generate the migration**

```bash
docker compose run --rm backend python manage.py makemigrations organizations
```

Expected: `Create model Organization`, `Create model Role`, `Create model Invitation`,
`Create model Membership`, `Create model RolePermission`, plus the three
`AddConstraint` operations, written to
`backend/domains/organizations/migrations/0001_initial.py`.

- [ ] **Step 8: Run the tests to verify they pass**

```bash
docker compose up -d
docker compose run --rm backend pytest domains/organizations/tests/test_models.py -v
```

Expected: 8 passed.

- [ ] **Step 9: Run the full gate**

```bash
bash scripts/test.sh
```

Expected: `All checks passed.` If `test_domains_do_not_import_django_request_layer`
fails, `models.py` imported something delivery-facing — fix the import, not the test.

- [ ] **Step 10: Commit**

```bash
git add backend/domains/organizations backend/config/settings/base.py
git commit -m "feat: add organization, membership, role, and invitation models"
```

---

### Task 11: The permission catalogue and resolution

**Files:**
- Create: `backend/domains/access/__init__.py`, `catalogue.py`, `services.py`,
  `tests/__init__.py`, `tests/test_catalogue.py`, `tests/test_resolution.py`

**Interfaces:**
- Consumes: `domains.organizations.models.Membership`, `RolePermission` from Task 10.
- Produces:
  - `catalogue.PERMISSIONS: Mapping[str, str]` — permission string to human label
  - `catalogue.ALL: frozenset[str]`, `catalogue.VIEW_PERMISSIONS: frozenset[str]`
  - `catalogue.ORG_VIEW`, `ORG_MANAGE`, `ORG_DELETE`, `ORG_MEMBERS_VIEW`,
    `ORG_MEMBERS_INVITE`, `ORG_MEMBERS_REMOVE`, `ORG_ROLES_VIEW`, `ORG_ROLES_MANAGE`
  - `catalogue.validate(permission: str) -> None`, raising `UnknownPermission`
  - `catalogue.validate_all(permissions: Iterable[str]) -> frozenset[str]`
  - `catalogue.UnknownPermission`
  - `services.resolve_permissions(*, user, organization) -> frozenset[str]`
  - `services.has_permission(*, user, organization, permission) -> bool`

`domains/access` is a separate domain from `domains/organizations` so the latter does
not become the grab-bag that "auth apps" typically become, and so Phase 3 billing
extends one catalogue instead of editing check sites.

**On the dependency direction.** Spec §1 states access imports organizations and
nothing but the delivery layer imports access. That holds here at module
granularity, which is the granularity that matters: `catalogue.py` is a leaf — it
imports nothing from `domains/` at all. `access/services.py` imports
`organizations/models.py`. Task 12's `organizations/services.py` imports only the
leaf `access/catalogue.py`. There is therefore no module-level import cycle, and no
module in `organizations` ever imports `access/services.py`.

Note that `catalogue.py` is not a Django app and needs no `apps.py`: it owns no
models, so nothing needs to be registered in `INSTALLED_APPS`.

- [ ] **Step 1: Write the failing catalogue test**

Create `backend/domains/access/tests/__init__.py` (empty) and
`backend/domains/access/tests/test_catalogue.py`:

```python
"""The permission vocabulary.

No database here: the catalogue is code, and asserting it without Django proves
it stays that way.
"""

import pytest

from domains.access import catalogue


def test_the_spec_vocabulary_is_present() -> None:
    assert catalogue.ALL == {
        "org.view",
        "org.manage",
        "org.delete",
        "org.members.view",
        "org.members.invite",
        "org.members.remove",
        "org.roles.view",
        "org.roles.manage",
    }


def test_every_permission_has_a_human_label() -> None:
    for permission, label in catalogue.PERMISSIONS.items():
        assert label.strip(), f"{permission} has no label to render in a role editor"


def test_the_catalogue_cannot_be_mutated_at_runtime() -> None:
    with pytest.raises(TypeError):
        catalogue.PERMISSIONS["org.pwn"] = "Owned"  # type: ignore[index]


def test_view_permissions_are_the_read_only_subset() -> None:
    assert catalogue.VIEW_PERMISSIONS == {
        "org.view",
        "org.members.view",
        "org.roles.view",
    }


def test_a_known_permission_validates() -> None:
    assert catalogue.validate("org.members.invite") is None


def test_a_typo_is_rejected_at_write_time() -> None:
    with pytest.raises(catalogue.UnknownPermission):
        catalogue.validate("org.member.invite")


def test_validate_all_returns_the_deduplicated_set() -> None:
    assert catalogue.validate_all(["org.view", "org.view", "org.manage"]) == {
        "org.view",
        "org.manage",
    }


def test_validate_all_names_the_offending_permission() -> None:
    with pytest.raises(catalogue.UnknownPermission, match="org.nope"):
        catalogue.validate_all(["org.view", "org.nope"])
```

- [ ] **Step 2: Write the failing resolution test**

Create `backend/domains/access/tests/test_resolution.py`:

```python
"""Permission resolution as a business rule, tested without an HTTP request.

Every authorization decision in the product funnels through these two functions,
so they are proven here rather than through a view.
"""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser

from domains.access import catalogue, services
from domains.organizations.models import (
    Membership,
    Organization,
    Role,
    RolePermission,
)

pytestmark = pytest.mark.django_db

User = get_user_model()

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def org() -> Organization:
    return Organization.objects.create(name="Acme", slug="acme", created_at=T0)


@pytest.fixture
def role(org: Organization) -> Role:
    role = Role.objects.create(organization=org, name="Editor")
    RolePermission.objects.create(role=role, permission="org.view")
    RolePermission.objects.create(role=role, permission="org.members.view")
    return role


def _user(email: str) -> object:
    return User.objects.create_user(email=email, password="pw-12345")


def test_an_active_member_resolves_to_their_role_permissions(
    org: Organization, role: Role
) -> None:
    user = _user("a@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert services.resolve_permissions(user=user, organization=org) == {
        "org.view",
        "org.members.view",
    }


def test_a_non_member_resolves_to_nothing(org: Organization, role: Role) -> None:
    user = _user("outsider@example.com")
    assert services.resolve_permissions(user=user, organization=org) == frozenset()


def test_an_invited_member_resolves_to_nothing(org: Organization, role: Role) -> None:
    """An unaccepted invitation is not access. This is the rule that stops an
    invite from being a back door."""
    user = _user("pending@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.INVITED
    )

    assert services.resolve_permissions(user=user, organization=org) == frozenset()


def test_an_anonymous_user_resolves_to_nothing(org: Organization) -> None:
    assert services.resolve_permissions(
        user=AnonymousUser(), organization=org
    ) == frozenset()


def test_membership_in_one_organization_grants_nothing_in_another(
    org: Organization, role: Role
) -> None:
    other = Organization.objects.create(name="Globex", slug="globex", created_at=T0)
    user = _user("a@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert services.resolve_permissions(user=user, organization=other) == frozenset()


def test_a_role_with_no_grants_resolves_to_nothing(org: Organization) -> None:
    empty = Role.objects.create(organization=org, name="Ghost")
    user = _user("ghost@example.com")
    Membership.objects.create(
        user=user, organization=org, role=empty, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert services.resolve_permissions(user=user, organization=org) == frozenset()


def test_has_permission_is_true_for_a_held_permission(
    org: Organization, role: Role
) -> None:
    user = _user("a@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert services.has_permission(user=user, organization=org, permission="org.view") is True


def test_has_permission_is_false_for_a_permission_not_held(
    org: Organization, role: Role
) -> None:
    user = _user("a@example.com")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    assert (
        services.has_permission(user=user, organization=org, permission="org.delete") is False
    )


def test_checking_an_unknown_permission_is_a_programming_error(
    org: Organization, role: Role
) -> None:
    """A misspelt check site must be loud. Returning False would silently deny
    forever and look like a working permission."""
    user = _user("a@example.com")
    with pytest.raises(catalogue.UnknownPermission):
        services.has_permission(user=user, organization=org, permission="org.vieww")
```

- [ ] **Step 3: Run both tests to verify they fail**

```bash
docker compose run --rm backend pytest domains/access -v
```

Expected: collection error — `ModuleNotFoundError: No module named 'domains.access'`.

- [ ] **Step 4: Write the catalogue**

Create `backend/domains/access/__init__.py` (empty) and
`backend/domains/access/catalogue.py`:

```python
"""The permission vocabulary.

Roles live in the database so an administrator can invent one without a deploy.
The strings those roles may reference are declared here, in code, because a
permission nothing checks is not a permission — it is a typo that grants
nothing, forever, silently.

validate() is what converts that silent failure into a write-time error: a role
can only ever be saved holding permissions this module knows about.

Products extend PERMISSIONS. Phase 3 adds billing.* to this same structure,
which is why permission checking is a separate domain from organizations.

This module imports nothing from domains/ — it is a leaf, so both
domains/organizations and domains/access/services can depend on it without a
cycle.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Final


class UnknownPermission(Exception):
    """A permission string that is not in the catalogue."""


ORG_VIEW: Final = "org.view"
ORG_MANAGE: Final = "org.manage"
ORG_DELETE: Final = "org.delete"
ORG_MEMBERS_VIEW: Final = "org.members.view"
ORG_MEMBERS_INVITE: Final = "org.members.invite"
ORG_MEMBERS_REMOVE: Final = "org.members.remove"
ORG_ROLES_VIEW: Final = "org.roles.view"
ORG_ROLES_MANAGE: Final = "org.roles.manage"

# MappingProxyType, not a plain dict: the catalogue is a compile-time constant,
# and a module-level dict is one stray line away from being mutated at runtime by
# a product that "just needed one more permission" at import time.
PERMISSIONS: Final[Mapping[str, str]] = MappingProxyType(
    {
        ORG_VIEW: "View the organization",
        ORG_MANAGE: "Edit organization settings",
        ORG_DELETE: "Delete the organization",
        ORG_MEMBERS_VIEW: "View members",
        ORG_MEMBERS_INVITE: "Invite members",
        ORG_MEMBERS_REMOVE: "Remove members",
        ORG_ROLES_VIEW: "View roles",
        ORG_ROLES_MANAGE: "Create and edit roles",
    }
)

ALL: Final[frozenset[str]] = frozenset(PERMISSIONS)

# The read-only subset, derived rather than restated, so a product that adds a
# `*.view` permission gets it in the Member role automatically instead of
# discovering the omission in production.
VIEW_PERMISSIONS: Final[frozenset[str]] = frozenset(
    permission for permission in PERMISSIONS if permission.endswith(".view")
)


def validate(permission: str) -> None:
    """Raise UnknownPermission unless the string is in the catalogue."""
    if permission not in PERMISSIONS:
        raise UnknownPermission(permission)


def validate_all(permissions: Iterable[str]) -> frozenset[str]:
    """Validate every permission and return the deduplicated set.

    Returns a set rather than None so callers cannot forget to deduplicate
    before writing RolePermission rows, which the unique constraint would then
    reject mid-transaction.
    """
    validated = frozenset(permissions)
    for permission in sorted(validated):
        validate(permission)
    return validated
```

- [ ] **Step 5: Write the resolution services**

Create `backend/domains/access/services.py`:

```python
"""Answering "may this user do this here?".

Every authorization decision in the product resolves through these two
functions. The DRF permission class in api/v1/permissions.py is a thin adapter
over has_permission and makes no decision of its own, which is what lets the
rules be proven without an HTTP request.

Permissions are always resolved fresh from the database rather than cached on
the user, so revoking a role takes effect on the next request rather than on the
next login.
"""

from __future__ import annotations

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import AnonymousUser

from domains.access import catalogue
from domains.organizations.models import Membership, Organization, RolePermission

UserLike = AbstractBaseUser | AnonymousUser


def resolve_permissions(
    *,
    user: UserLike,
    organization: Organization,
) -> frozenset[str]:
    """Return every permission this user holds in this organization.

    A non-member and an invited-but-not-yet-active member both resolve to the
    empty set. Treating an unaccepted invitation as access would make an invite a
    back door into the organization it was only offering.
    """
    if not user.is_authenticated:
        return frozenset()

    membership = (
        Membership.objects.filter(
            user=user,
            organization=organization,
            status=Membership.Status.ACTIVE,
        )
        .only("id", "role_id")
        .first()
    )
    if membership is None:
        return frozenset()

    return frozenset(
        RolePermission.objects.filter(role_id=membership.role_id).values_list(
            "permission", flat=True
        )
    )


def has_permission(
    *,
    user: UserLike,
    organization: Organization,
    permission: str,
) -> bool:
    """Whether this user holds this permission in this organization.

    The permission string is validated first, so a misspelt check site raises
    UnknownPermission instead of quietly denying everyone forever — a denial that
    looks exactly like a working permission check.
    """
    catalogue.validate(permission)
    return permission in resolve_permissions(user=user, organization=organization)
```

- [ ] **Step 6: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest domains/access -v
```

Expected: 17 passed (8 catalogue, 9 resolution).

- [ ] **Step 7: Run the full gate**

```bash
bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 8: Commit**

```bash
git add backend/domains/access
git commit -m "feat: add permission catalogue and org-scoped permission resolution"
```

---

### Task 12: Organization creation and the last-owner rule

**Files:**
- Create: `backend/domains/organizations/services.py`
- Create: `backend/domains/organizations/tests/test_creation.py`,
  `tests/test_last_owner.py`

**Interfaces:**
- Consumes: `domains.organizations.models.*` and `errors.*` from Task 10;
  `domains.access.catalogue` from Task 11.
- Produces:
  - `services.create_organization(*, name, owner, now) -> Organization`
  - `services.remove_member(*, organization, user) -> None`
  - `services.assign_role(*, organization, user, role) -> Membership`
  - `services.OWNER`, `services.ADMIN`, `services.MEMBER` — the system role names
  - `services.system_role(*, organization, name) -> Role`

The last-owner rule is enforced here, in the domain service, and not in a view or
serializer. That is the whole point: the rule then holds identically whether the
removal came from an API call, the Django admin, a data migration, or a management
command. A view-level check protects one caller; this protects all of them.

- [ ] **Step 1: Write the failing creation test**

Create `backend/domains/organizations/tests/test_creation.py`:

```python
"""Organization creation and system-role seeding."""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model

from domains.access import catalogue
from domains.organizations import services
from domains.organizations.models import Membership, Role, RolePermission

pytestmark = pytest.mark.django_db

User = get_user_model()

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def owner() -> object:
    return User.objects.create_user(email="owner@example.com", password="pw-12345")


def _permissions(organization: object, role_name: str) -> set[str]:
    role = Role.objects.get(organization=organization, name=role_name)
    return set(
        RolePermission.objects.filter(role=role).values_list("permission", flat=True)
    )


def test_creation_slugifies_the_name(owner: object) -> None:
    org = services.create_organization(name="Acme Widgets, Inc.", owner=owner, now=T0)
    assert org.slug == "acme-widgets-inc"
    assert org.created_at == T0


def test_a_colliding_name_gets_a_distinct_slug(owner: object) -> None:
    first = services.create_organization(name="Acme", owner=owner, now=T0)
    second = User.objects.create_user(email="two@example.com", password="pw-12345")
    other = services.create_organization(name="Acme", owner=second, now=T0)

    assert first.slug == "acme"
    assert other.slug == "acme-2", "slugs are URL identity; they cannot collide"


def test_an_unsluggable_name_still_produces_a_slug(owner: object) -> None:
    org = services.create_organization(name="日本語", owner=owner, now=T0)
    assert org.slug, "a slug is mandatory; it is the URL segment for every org endpoint"


def test_creation_seeds_exactly_three_system_roles(owner: object) -> None:
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    roles = Role.objects.filter(organization=org)

    assert set(roles.values_list("name", flat=True)) == {"Owner", "Admin", "Member"}
    assert all(role.is_system for role in roles)


def test_owner_holds_every_catalogue_permission(owner: object) -> None:
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    assert _permissions(org, services.OWNER) == set(catalogue.ALL)


def test_admin_holds_everything_except_deletion(owner: object) -> None:
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    assert _permissions(org, services.ADMIN) == set(catalogue.ALL) - {catalogue.ORG_DELETE}


def test_member_holds_only_the_view_permissions(owner: object) -> None:
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    assert _permissions(org, services.MEMBER) == set(catalogue.VIEW_PERMISSIONS)


def test_the_creator_becomes_an_active_owner(owner: object) -> None:
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    membership = Membership.objects.get(organization=org, user=owner)

    assert membership.status == Membership.Status.ACTIVE
    assert membership.joined_at == T0
    assert membership.role.name == services.OWNER
```

- [ ] **Step 2: Write the failing last-owner test**

Create `backend/domains/organizations/tests/test_last_owner.py`:

```python
"""The last-owner rule.

An organization with no active Owner is unadministrable and unrecoverable
without database access, so the domain refuses to create one — regardless of
whether the caller is an API view, the Django admin, or a management command.
"""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model

from domains.organizations import services
from domains.organizations.errors import LastOwnerRemoval, NotAMember
from domains.organizations.models import Membership, Organization, Role

pytestmark = pytest.mark.django_db

User = get_user_model()

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def owner() -> object:
    return User.objects.create_user(email="owner@example.com", password="pw-12345")


@pytest.fixture
def org(owner: object) -> Organization:
    return services.create_organization(name="Acme", owner=owner, now=T0)


def _join(org: Organization, email: str, role_name: str) -> object:
    user = User.objects.create_user(email=email, password="pw-12345")
    Membership.objects.create(
        user=user,
        organization=org,
        role=Role.objects.get(organization=org, name=role_name),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )
    return user


def test_removing_the_only_owner_is_refused(org: Organization, owner: object) -> None:
    with pytest.raises(LastOwnerRemoval):
        services.remove_member(organization=org, user=owner)

    assert Membership.objects.filter(organization=org, user=owner).exists()


def test_demoting_the_only_owner_is_refused(org: Organization, owner: object) -> None:
    member_role = Role.objects.get(organization=org, name=services.MEMBER)
    with pytest.raises(LastOwnerRemoval):
        services.assign_role(organization=org, user=owner, role=member_role)

    assert Membership.objects.get(organization=org, user=owner).role.name == services.OWNER


def test_removing_one_of_two_owners_succeeds(org: Organization, owner: object) -> None:
    second = _join(org, "two@example.com", services.OWNER)

    services.remove_member(organization=org, user=owner)

    assert not Membership.objects.filter(organization=org, user=owner).exists()
    assert Membership.objects.filter(organization=org, user=second).exists()


def test_demoting_one_of_two_owners_succeeds(org: Organization, owner: object) -> None:
    _join(org, "two@example.com", services.OWNER)
    member_role = Role.objects.get(organization=org, name=services.MEMBER)

    services.assign_role(organization=org, user=owner, role=member_role)

    assert Membership.objects.get(organization=org, user=owner).role.name == services.MEMBER


def test_an_invited_owner_does_not_count_as_cover(
    org: Organization, owner: object
) -> None:
    """A pending invite is not an administrator. Counting it would let the last
    real Owner leave and strand the organization."""
    invited = User.objects.create_user(email="pending@example.com", password="pw-12345")
    Membership.objects.create(
        user=invited,
        organization=org,
        role=Role.objects.get(organization=org, name=services.OWNER),
        status=Membership.Status.INVITED,
    )

    with pytest.raises(LastOwnerRemoval):
        services.remove_member(organization=org, user=owner)


def test_removing_a_non_owner_is_unaffected(org: Organization) -> None:
    member = _join(org, "member@example.com", services.MEMBER)
    services.remove_member(organization=org, user=member)
    assert not Membership.objects.filter(organization=org, user=member).exists()


def test_removing_a_non_member_raises(org: Organization) -> None:
    stranger = User.objects.create_user(email="nobody@example.com", password="pw-12345")
    with pytest.raises(NotAMember):
        services.remove_member(organization=org, user=stranger)


def test_promoting_a_member_to_owner_succeeds(org: Organization) -> None:
    member = _join(org, "member@example.com", services.MEMBER)
    owner_role = Role.objects.get(organization=org, name=services.OWNER)

    membership = services.assign_role(organization=org, user=member, role=owner_role)

    assert membership.role.name == services.OWNER
```

- [ ] **Step 3: Run both tests to verify they fail**

```bash
docker compose run --rm backend pytest domains/organizations/tests/test_creation.py domains/organizations/tests/test_last_owner.py -v
```

Expected: `ImportError: cannot import name 'services' from 'domains.organizations'`.

- [ ] **Step 4: Write the services**

Create `backend/domains/organizations/services.py`:

```python
"""Tenancy workflows.

Business rules live here, not in views or serializers. The last-owner rule in
particular is enforced at this layer so it holds identically for an API call, the
Django admin, a data migration, and a management command — a check in a view
protects exactly one caller.

This module imports domains.access.catalogue, which is a leaf module with no
imports of its own from domains/, so there is no cycle with
domains/access/services.py (which imports this app's models).
"""

from __future__ import annotations

import datetime as dt

from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction
from django.utils.text import slugify

from domains.access import catalogue

from .errors import LastOwnerRemoval, NotAMember
from .models import Membership, Organization, Role, RolePermission

OWNER = "Owner"
ADMIN = "Admin"
MEMBER = "Member"

# The seed. Owner holds everything, because an organization needs one role that
# can always dig itself out. Admin is everything short of destroying the tenant,
# which is the one action that should require the actual owner. Member is the
# derived read-only subset, so a product that adds a `*.view` permission gets it
# here without editing this table.
_SYSTEM_ROLES: tuple[tuple[str, str, frozenset[str]], ...] = (
    (
        OWNER,
        "Full control, including deleting the organization.",
        catalogue.ALL,
    ),
    (
        ADMIN,
        "Manages the organization, its members, and its roles.",
        catalogue.ALL - {catalogue.ORG_DELETE},
    ),
    (
        MEMBER,
        "Read-only access to the organization.",
        catalogue.VIEW_PERMISSIONS,
    ),
)

_SLUG_FALLBACK = "org"


def _unique_slug(name: str) -> str:
    """Derive a URL-safe slug, appending a counter until it is free.

    The slug is the organization's identity in every org-scoped URL, so a
    collision is not a cosmetic problem — it would route one tenant's request at
    another's data. Names that slugify to nothing (non-Latin scripts, punctuation
    only) fall back to a generated slug rather than failing the registration that
    triggered them.
    """
    base = slugify(name) or _SLUG_FALLBACK
    candidate = base
    suffix = 2
    while Organization.objects.filter(slug=candidate).exists():
        candidate = f"{base}-{suffix}"
        suffix += 1
    return candidate


def system_role(*, organization: Organization, name: str) -> Role:
    """Fetch one of the seeded roles by name."""
    return Role.objects.get(organization=organization, name=name, is_system=True)


@transaction.atomic
def create_organization(
    *,
    name: str,
    owner: AbstractBaseUser,
    now: dt.datetime,
) -> Organization:
    """Create an organization, seed its system roles, and make the creator Owner.

    All of it in one transaction: an organization that exists without roles, or
    with roles but no Owner, is unusable and unrecoverable through the product's
    own surface.
    """
    organization = Organization.objects.create(
        name=name.strip(),
        slug=_unique_slug(name),
        created_at=now,
    )

    roles: dict[str, Role] = {}
    for role_name, description, permissions in _SYSTEM_ROLES:
        role = Role.objects.create(
            organization=organization,
            name=role_name,
            is_system=True,
            description=description,
        )
        RolePermission.objects.bulk_create(
            RolePermission(role=role, permission=permission)
            for permission in sorted(permissions)
        )
        roles[role_name] = role

    Membership.objects.create(
        user=owner,
        organization=organization,
        role=roles[OWNER],
        status=Membership.Status.ACTIVE,
        joined_at=now,
    )
    return organization


def _membership(*, organization: Organization, user: AbstractBaseUser) -> Membership:
    membership = Membership.objects.filter(organization=organization, user=user).first()
    if membership is None:
        raise NotAMember(f"{user} is not a member of {organization.slug}.")
    return membership


def _other_active_owners(*, organization: Organization, excluding: Membership) -> int:
    """Count active Owners other than this membership.

    Only ACTIVE memberships count. An invited Owner has accepted nothing and can
    administer nothing, so treating one as cover would let the last real Owner
    leave and strand the organization.
    """
    return (
        Membership.objects.filter(
            organization=organization,
            status=Membership.Status.ACTIVE,
            role__is_system=True,
            role__name=OWNER,
        )
        .exclude(pk=excluding.pk)
        .count()
    )


def _is_active_owner(membership: Membership) -> bool:
    return (
        membership.status == Membership.Status.ACTIVE
        and membership.role.is_system
        and membership.role.name == OWNER
    )


@transaction.atomic
def remove_member(*, organization: Organization, user: AbstractBaseUser) -> None:
    """Remove a member, refusing to leave the organization without an Owner."""
    membership = _membership(organization=organization, user=user)

    if _is_active_owner(membership) and not _other_active_owners(
        organization=organization, excluding=membership
    ):
        raise LastOwnerRemoval(
            f"{organization.slug} would be left with no active Owner."
        )

    membership.delete()


@transaction.atomic
def assign_role(
    *,
    organization: Organization,
    user: AbstractBaseUser,
    role: Role,
) -> Membership:
    """Move a member to a different role.

    Demotion is removal by another name as far as the last-owner rule is
    concerned: an organization whose only Owner becomes a Member is just as
    stranded as one whose only Owner was deleted.
    """
    if role.organization_id != organization.pk:
        raise NotAMember(f"Role {role.pk} does not belong to {organization.slug}.")

    membership = _membership(organization=organization, user=user)

    losing_ownership = _is_active_owner(membership) and not (
        role.is_system and role.name == OWNER
    )
    if losing_ownership and not _other_active_owners(
        organization=organization, excluding=membership
    ):
        raise LastOwnerRemoval(
            f"{organization.slug} would be left with no active Owner."
        )

    membership.role = role
    membership.save(update_fields=["role"])
    return membership
```

- [ ] **Step 5: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest domains/organizations/tests/test_creation.py domains/organizations/tests/test_last_owner.py -v
```

Expected: 16 passed (8 creation, 8 last-owner).

- [ ] **Step 6: Run the full gate**

```bash
bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 7: Commit**

```bash
git add backend/domains/organizations
git commit -m "feat: add organization creation with seeded roles and the last-owner rule"
```

---

### Task 13: Invitations and membership management

**Files:**
- Create: `backend/domains/organizations/tests/test_invitations.py`,
  `tests/test_roles.py`, `tests/conftest.py`
- Modify: `backend/domains/accounts/tokens.py`,
  `backend/domains/organizations/services.py`

**Interfaces:**
- Consumes: `domains.accounts.tokens.hash_token`,
  `domains.accounts.ports.EmailSender`, `domains.access.catalogue`,
  `domains.organizations.models.*`, `errors.*`.
- Produces:
  - `domains.accounts.tokens.hash_token(raw_token: str) -> str` (already public as
    of Task 2; the only hashing implementation in the codebase)
  - `services.invite_member(*, organization, email, role, invited_by, send_email, now, invite_url) -> Invitation`
  - `services.accept_invitation(*, raw_token, user, now) -> Membership`
  - `services.revoke_invitation(*, invitation) -> None`
  - `services.create_role(*, organization, name, permissions, description="") -> Role`
  - `services.set_role_permissions(*, role, permissions) -> Role`
  - `services.delete_role(*, role) -> None`
  - `services.INVITATION_LIFETIME: timedelta` (14 days)

**On reusing the hashing.** `Invitation` cannot subclass
`domains.accounts.models.TokenBase`: `TokenBase.user` is a non-null foreign key to
`User`, and an invitation is keyed on an *email address* that may have no account
yet. What it must not do is copy the hashing. Task 2 therefore defines `hash_token`
as public precisely so this task can import it. There remains exactly one SHA-256
call site in the backend, which is what makes it auditable.

That import gives `domains/organizations` a dependency on `domains/accounts`. It is
one-way and stays that way: `domains/accounts` never imports `domains/organizations`,
which is precisely the constraint Task 15 preserves by orchestrating registration at
the delivery layer.

- [ ] **Step 1: Write the shared fixtures**

Create `backend/domains/organizations/tests/conftest.py`:

```python
"""Fixtures shared by the organizations domain tests.

The email sender is the fake from the accounts domain rather than a second copy:
one fake, one contract, no drift.
"""

from __future__ import annotations

import datetime as dt

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser

from domains.organizations import services
from domains.organizations.models import Organization

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)

User = get_user_model()


@pytest.fixture
def owner() -> AbstractBaseUser:
    return User.objects.create_user(email="owner@example.com", password="pw-12345")


@pytest.fixture
def org(owner: AbstractBaseUser) -> Organization:
    return services.create_organization(name="Acme", owner=owner, now=T0)
```

- [ ] **Step 2: Write the failing invitation test**

Create `backend/domains/organizations/tests/test_invitations.py`:

```python
"""Invitation issue, acceptance, and revocation."""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser

from domains.accounts.tests.conftest import FakeEmailSender
from domains.organizations import services
from domains.organizations.errors import InvalidInvitation
from domains.organizations.models import Invitation, Membership, Organization, Role

from .conftest import T0

pytestmark = pytest.mark.django_db

User = get_user_model()

INVITE_URL = "https://app.example.com/invitations/accept"


def _invite(
    org: Organization,
    owner: AbstractBaseUser,
    sender: FakeEmailSender,
    email: str = "invitee@example.com",
    now: dt.datetime = T0,
) -> Invitation:
    return services.invite_member(
        organization=org,
        email=email,
        role=services.system_role(organization=org, name=services.MEMBER),
        invited_by=owner,
        send_email=sender,
        now=now,
        invite_url=INVITE_URL,
    )


def _token_from(body: str) -> str:
    return body.split(INVITE_URL + "?token=")[1].split()[0]


def test_invitation_emails_a_link(org: Organization, owner: AbstractBaseUser) -> None:
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    assert sender.last.to == "invitee@example.com"
    assert INVITE_URL in sender.last.body


def test_the_emailed_token_is_not_the_stored_token(
    org: Organization, owner: AbstractBaseUser
) -> None:
    sender = FakeEmailSender()
    invitation = _invite(org, owner, sender)
    assert invitation.token_hash not in sender.last.body


def test_the_email_is_normalised(org: Organization, owner: AbstractBaseUser) -> None:
    sender = FakeEmailSender()
    invitation = _invite(org, owner, sender, email="  Invitee@Example.COM ")
    assert invitation.email == "invitee@example.com"


def test_an_existing_user_gets_an_invited_membership(
    org: Organization, owner: AbstractBaseUser
) -> None:
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    sender = FakeEmailSender()

    _invite(org, owner, sender)

    membership = Membership.objects.get(organization=org, user=user)
    assert membership.status == Membership.Status.INVITED
    assert membership.joined_at is None


def test_an_unknown_email_gets_no_membership_yet(
    org: Organization, owner: AbstractBaseUser
) -> None:
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    assert Membership.objects.filter(organization=org).count() == 1, "only the owner"


def test_inviting_an_active_member_is_refused(
    org: Organization, owner: AbstractBaseUser
) -> None:
    sender = FakeEmailSender()
    with pytest.raises(services.AlreadyAMember):
        _invite(org, owner, sender, email="owner@example.com")


def test_acceptance_creates_an_active_membership(
    org: Organization, owner: AbstractBaseUser
) -> None:
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")

    membership = services.accept_invitation(raw_token=raw, user=user, now=T0)

    assert membership.status == Membership.Status.ACTIVE
    assert membership.joined_at == T0
    assert membership.role.name == services.MEMBER


def test_acceptance_upgrades_an_existing_invited_membership(
    org: Organization, owner: AbstractBaseUser
) -> None:
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)

    services.accept_invitation(raw_token=raw, user=user, now=T0)

    assert Membership.objects.filter(organization=org, user=user).count() == 1
    assert (
        Membership.objects.get(organization=org, user=user).status
        == Membership.Status.ACTIVE
    )


def test_an_invitation_is_single_use(org: Organization, owner: AbstractBaseUser) -> None:
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    services.accept_invitation(raw_token=raw, user=user, now=T0)

    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token=raw, user=user, now=T0)


def test_an_invitation_expires(org: Organization, owner: AbstractBaseUser) -> None:
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    too_late = T0 + services.INVITATION_LIFETIME + dt.timedelta(seconds=1)

    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token=raw, user=user, now=too_late)


def test_an_invitation_cannot_be_claimed_by_a_different_address(
    org: Organization, owner: AbstractBaseUser
) -> None:
    """A leaked link must not become a membership for whoever found it."""
    sender = FakeEmailSender()
    _invite(org, owner, sender)
    raw = _token_from(sender.last.body)
    interloper = User.objects.create_user(email="other@example.com", password="pw-12345")

    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token=raw, user=interloper, now=T0)


def test_an_unknown_token_is_refused() -> None:
    user = User.objects.create_user(email="a@example.com", password="pw-12345")
    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token="not-a-real-token", user=user, now=T0)


def test_revocation_kills_the_link_and_the_pending_membership(
    org: Organization, owner: AbstractBaseUser
) -> None:
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    sender = FakeEmailSender()
    invitation = _invite(org, owner, sender)
    raw = _token_from(sender.last.body)

    services.revoke_invitation(invitation=invitation)

    assert not Membership.objects.filter(organization=org, user=user).exists()
    with pytest.raises(InvalidInvitation):
        services.accept_invitation(raw_token=raw, user=user, now=T0)


def test_the_invited_role_must_belong_to_the_organization(
    org: Organization, owner: AbstractBaseUser
) -> None:
    other_owner = User.objects.create_user(email="x@example.com", password="pw-12345")
    other = services.create_organization(name="Globex", owner=other_owner, now=T0)
    foreign_role: Role = services.system_role(organization=other, name=services.MEMBER)

    with pytest.raises(services.NotAMember):
        services.invite_member(
            organization=org,
            email="invitee@example.com",
            role=foreign_role,
            invited_by=owner,
            send_email=FakeEmailSender(),
            now=T0,
            invite_url=INVITE_URL,
        )
```

- [ ] **Step 3: Write the failing role test**

Create `backend/domains/organizations/tests/test_roles.py`:

```python
"""Custom role management, and the immutability of the seeded ones."""

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser

from domains.access import catalogue
from domains.organizations import services
from domains.organizations.errors import RoleInUse, SystemRoleImmutable
from domains.organizations.models import Membership, Organization, Role, RolePermission

from .conftest import T0

pytestmark = pytest.mark.django_db

User = get_user_model()


def _permissions(role: Role) -> set[str]:
    return set(RolePermission.objects.filter(role=role).values_list("permission", flat=True))


def test_a_custom_role_is_created_with_its_permissions(org: Organization) -> None:
    role = services.create_role(
        organization=org,
        name="Editor",
        permissions=["org.view", "org.members.view"],
        description="Reads members.",
    )

    assert role.is_system is False
    assert _permissions(role) == {"org.view", "org.members.view"}


def test_a_role_cannot_hold_a_permission_that_does_not_exist(org: Organization) -> None:
    """Caught at write time, not at check time — a permission nothing checks is a
    permission that silently grants nothing forever."""
    with pytest.raises(catalogue.UnknownPermission):
        services.create_role(organization=org, name="Editor", permissions=["org.viewww"])

    assert not Role.objects.filter(organization=org, name="Editor").exists()


def test_setting_permissions_replaces_rather_than_adds(org: Organization) -> None:
    role = services.create_role(
        organization=org, name="Editor", permissions=["org.view", "org.members.view"]
    )

    services.set_role_permissions(role=role, permissions=["org.roles.view"])

    assert _permissions(role) == {"org.roles.view"}


def test_duplicate_permissions_are_deduplicated(org: Organization) -> None:
    role = services.create_role(
        organization=org, name="Editor", permissions=["org.view", "org.view"]
    )
    assert _permissions(role) == {"org.view"}


def test_a_system_role_cannot_have_its_permissions_changed(org: Organization) -> None:
    owner_role = services.system_role(organization=org, name=services.OWNER)
    with pytest.raises(SystemRoleImmutable):
        services.set_role_permissions(role=owner_role, permissions=["org.view"])

    assert _permissions(owner_role) == set(catalogue.ALL)


def test_a_system_role_cannot_be_deleted(org: Organization) -> None:
    member_role = services.system_role(organization=org, name=services.MEMBER)
    with pytest.raises(SystemRoleImmutable):
        services.delete_role(role=member_role)

    assert Role.objects.filter(pk=member_role.pk).exists()


def test_an_unused_custom_role_is_deletable(org: Organization) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])
    services.delete_role(role=role)
    assert not Role.objects.filter(pk=role.pk).exists()


def test_a_role_still_held_by_a_member_is_not_deletable(org: Organization) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])
    user = User.objects.create_user(email="e@example.com", password="pw-12345")
    Membership.objects.create(
        user=user, organization=org, role=role, status=Membership.Status.ACTIVE, joined_at=T0
    )

    with pytest.raises(RoleInUse):
        services.delete_role(role=role)


def test_role_names_are_unique_within_an_organization(org: Organization) -> None:
    services.create_role(organization=org, name="Editor", permissions=["org.view"])
    with pytest.raises(Exception):
        services.create_role(organization=org, name="Editor", permissions=["org.view"])


def test_a_custom_role_may_be_assigned_to_a_member(
    org: Organization, owner: AbstractBaseUser
) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])
    user = User.objects.create_user(email="e@example.com", password="pw-12345")
    Membership.objects.create(
        user=user,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )

    membership = services.assign_role(organization=org, user=user, role=role)

    assert membership.role == role
```

- [ ] **Step 4: Run both tests to verify they fail**

```bash
docker compose run --rm backend pytest domains/organizations/tests/test_invitations.py domains/organizations/tests/test_roles.py -v
```

Expected: `AttributeError: module 'domains.organizations.services' has no attribute 'invite_member'`.

- [ ] **Step 5: Make the token hashing public and reusable**

Replace `backend/domains/accounts/tokens.py` in full. The only change is that
`_hash` becomes the public `hash_token`, so `domains/organizations` can reuse it
rather than write a second SHA-256 call site:

```python
"""Issuing and consuming single-use tokens.

Generic over the token model so verification and password reset share one
audited implementation, rather than two near-identical ones that drift apart.

hash_token is public rather than private because domains/organizations issues
invitation tokens that cannot use TokenBase — an invitation is keyed on an email
address that may have no account yet — but must not reimplement the hashing.
One hashing implementation, one thing to audit.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import secrets
from typing import TypeVar

from .errors import InvalidToken
from .models import TokenBase, User

T = TypeVar("T", bound=TokenBase)


def hash_token(raw_token: str) -> str:
    """SHA-256 is correct here, unlike for passwords.

    These tokens are 256 bits of cryptographic randomness, so they are not
    brute-forceable and need no key stretching. Passwords are low-entropy and
    must keep using Django's deliberately slow hashers.
    """
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def issue(
    model: type[T],
    *,
    user: User,
    lifetime: dt.timedelta,
    now: dt.datetime,
) -> tuple[T, str]:
    """Create a token row and return it with the plaintext, which is not stored."""
    raw_token = secrets.token_urlsafe(32)
    row = model.objects.create(
        user=user,
        token_hash=hash_token(raw_token),
        expires_at=now + lifetime,
    )
    return row, raw_token


def consume(model: type[T], *, raw_token: str, now: dt.datetime) -> T:
    """Mark a token used and return it, or raise InvalidToken.

    Unknown, expired, and already-used tokens all raise the same error, so
    neither the caller nor an attacker can tell them apart.
    """
    try:
        row = model.objects.get(token_hash=hash_token(raw_token))
    except model.DoesNotExist as exc:
        raise InvalidToken("Unknown token.") from exc

    if row.used_at is not None:
        raise InvalidToken("Token already used.")
    if row.expires_at <= now:
        raise InvalidToken("Token expired.")

    row.used_at = now
    row.save(update_fields=["used_at"])
    return row
```

- [ ] **Step 6: Extend the organizations services**

Append to `backend/domains/organizations/services.py`:

```python
INVITATION_LIFETIME = dt.timedelta(days=14)

_INVITATION_SUBJECT = "You have been invited to join an organization"


def _normalise_email(email: str) -> str:
    return email.strip().lower()


def _require_own_role(*, organization: Organization, role: Role) -> None:
    """Reject a role belonging to another organization.

    Without this check, a caller could hand a foreign role's primary key to an
    invite and grant permissions defined by a tenant they do not control.
    """
    if role.organization_id != organization.pk:
        raise NotAMember(f"Role {role.pk} does not belong to {organization.slug}.")


@transaction.atomic
def invite_member(
    *,
    organization: Organization,
    email: str,
    role: Role,
    invited_by: AbstractBaseUser | None,
    send_email: EmailSender,
    now: dt.datetime,
    invite_url: str,
) -> Invitation:
    """Invite an address to the organization and email it a single-use link.

    An Invitation row is always written, because it is what carries the token and
    the eventual acceptance. If the address already belongs to a user, a
    Membership is additionally created in `invited` status so the pending invite
    is visible in the member list rather than only in the recipient's inbox. If
    it does not, the Invitation alone stands, and converts when that address
    registers.

    Only the hash is stored; the plaintext exists only in the email.
    """
    _require_own_role(organization=organization, role=role)
    normalised = _normalise_email(email)

    existing = Membership.objects.filter(
        organization=organization,
        user__email=normalised,
        status=Membership.Status.ACTIVE,
    ).exists()
    if existing:
        raise AlreadyAMember(f"{normalised} is already a member of {organization.slug}.")

    raw_token = secrets.token_urlsafe(32)
    invitation = Invitation.objects.create(
        organization=organization,
        email=normalised,
        role=role,
        token_hash=hash_token(raw_token),
        expires_at=now + INVITATION_LIFETIME,
        invited_by=invited_by,
        created_at=now,
    )

    user = get_user_model().objects.filter(email=normalised).first()
    if user is not None:
        Membership.objects.update_or_create(
            organization=organization,
            user=user,
            defaults={"role": role, "status": Membership.Status.INVITED},
        )

    send_email.send(
        to=normalised,
        subject=_INVITATION_SUBJECT,
        body=(
            f"You have been invited to join {organization.name} as {role.name}.\n\n"
            f"{invite_url}?token={raw_token}\n\n"
            "The invitation expires in 14 days."
        ),
    )
    return invitation


@transaction.atomic
def accept_invitation(
    *,
    raw_token: str,
    user: AbstractBaseUser,
    now: dt.datetime,
) -> Membership:
    """Convert an invitation into an active membership.

    The accepting user's address must match the invited address. Without that
    check a leaked link would become a membership for whoever found it, which is
    the entire threat an invitation token is supposed to contain.

    Unknown, expired, revoked, already-accepted, and mis-addressed invitations
    all raise the same error, so the caller cannot use this to probe which links
    are live.
    """
    invitation = Invitation.objects.filter(token_hash=hash_token(raw_token)).first()
    if invitation is None:
        raise InvalidInvitation("Unknown invitation.")
    if invitation.accepted_at is not None:
        raise InvalidInvitation("Invitation already accepted.")
    if invitation.expires_at <= now:
        raise InvalidInvitation("Invitation expired.")
    if _normalise_email(getattr(user, "email", "")) != invitation.email:
        raise InvalidInvitation("Invitation was issued to a different address.")

    membership, _ = Membership.objects.update_or_create(
        organization=invitation.organization,
        user=user,
        defaults={
            "role": invitation.role,
            "status": Membership.Status.ACTIVE,
            "joined_at": now,
        },
    )

    invitation.accepted_at = now
    invitation.save(update_fields=["accepted_at"])
    return membership


@transaction.atomic
def revoke_invitation(*, invitation: Invitation) -> None:
    """Withdraw an invitation and any membership it created in `invited` status.

    The row is deleted rather than flagged: a revoked invitation must not be
    accepted, and the surest way to guarantee that is for its hash to no longer
    exist. An already-accepted invitation is not revocable this way — use
    remove_member, which is where the last-owner rule lives.
    """
    if invitation.accepted_at is not None:
        raise InvalidInvitation("An accepted invitation cannot be revoked.")

    Membership.objects.filter(
        organization=invitation.organization,
        user__email=invitation.email,
        status=Membership.Status.INVITED,
    ).delete()
    invitation.delete()


@transaction.atomic
def create_role(
    *,
    organization: Organization,
    name: str,
    permissions: Iterable[str],
    description: str = "",
) -> Role:
    """Create a custom role holding the given catalogue permissions."""
    validated = catalogue.validate_all(permissions)
    role = Role.objects.create(
        organization=organization,
        name=name.strip(),
        is_system=False,
        description=description,
    )
    RolePermission.objects.bulk_create(
        RolePermission(role=role, permission=permission) for permission in sorted(validated)
    )
    return role


@transaction.atomic
def set_role_permissions(*, role: Role, permissions: Iterable[str]) -> Role:
    """Replace a role's grants wholesale.

    Replace rather than merge, because a role editor that renders checkboxes
    submits the desired end state — merging would make unchecking a box a no-op.

    System roles are refused: an administrator who strips Owner of org.manage
    locks every human out of the organization with no way back through the
    product's own surface.
    """
    if role.is_system:
        raise SystemRoleImmutable(f"{role.name} is a system role and cannot be edited.")

    validated = catalogue.validate_all(permissions)
    RolePermission.objects.filter(role=role).delete()
    RolePermission.objects.bulk_create(
        RolePermission(role=role, permission=permission) for permission in sorted(validated)
    )
    return role


@transaction.atomic
def delete_role(*, role: Role) -> None:
    """Delete a custom role that nobody holds.

    Refusing while it is in use is deliberate: the alternatives are deleting the
    memberships along with it (silent access loss) or silently reassigning those
    people to some other role (silent access change). Both are worse than making
    the caller decide.
    """
    if role.is_system:
        raise SystemRoleImmutable(f"{role.name} is a system role and cannot be deleted.")
    if Membership.objects.filter(role=role).exists():
        raise RoleInUse(f"{role.name} is still assigned to at least one member.")

    RolePermission.objects.filter(role=role).delete()
    role.delete()
```

Then replace the import block at the top of the same file with:

```python
from __future__ import annotations

import datetime as dt
import secrets
from collections.abc import Iterable

from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction
from django.utils.text import slugify

from domains.access import catalogue
from domains.accounts.ports import EmailSender
from domains.accounts.tokens import hash_token

from .errors import (
    AlreadyAMember,
    InvalidInvitation,
    LastOwnerRemoval,
    NotAMember,
    RoleInUse,
    SystemRoleImmutable,
)
from .models import Invitation, Membership, Organization, Role, RolePermission
```

- [ ] **Step 7: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest domains/organizations domains/accounts -v
```

Expected: 24 accounts + 8 model + 16 creation/last-owner + 14 invitation + 10 role
= 72 passed. The accounts suite must still pass unchanged: renaming `_hash` to
`hash_token` is internal to `tokens.py` and no test referenced the private name.

- [ ] **Step 8: Run the full gate**

```bash
bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 9: Commit**

```bash
git add backend/domains
git commit -m "feat: add invitations, membership conversion, and custom role management"
```

---

### Task 14: `HasOrgPermission` and org-scoped endpoints

**Files:**
- Create: `backend/api/v1/permissions.py`
- Create: `backend/api/v1/orgs/__init__.py`, `orgs/serializers.py`, `orgs/views.py`,
  `orgs/urls.py`
- Create: `backend/api/v1/tests/test_org_permissions.py`, `tests/test_org_endpoints.py`
- Modify: `backend/api/v1/urls.py`

**Interfaces:**
- Consumes: `domains.access.services.has_permission`,
  `domains.access.services.resolve_permissions`, `domains.access.catalogue`,
  `domains.organizations.services.*`, `api.v1.authentication.CookieJWTAuthentication`
  (Task 7), the error envelope handler (Task 6).
- Produces:
  - `api.v1.permissions.HasOrgPermission(required_permission: str) -> type[BasePermission]`
  - `api.v1.permissions.get_organization(request) -> Organization`
  - Endpoints under `/api/v1/orgs/` (see Step 5)

**Why `HasOrgPermission` is a factory, not a configured instance.** DRF's
`APIView.get_permissions` does `[permission() for permission in permission_classes]`
— it instantiates every entry. Putting a configured *instance* in that list would
have DRF call the instance. So `HasOrgPermission("org.members.invite")` returns a
`BasePermission` **subclass** carrying the required permission as a class attribute.
This also types cleanly: `permission_classes` is a list of classes, as DRF declares.

**Why a foreign organization is 404 and not 403.** Spec §3: a 403 confirms the
organization exists. Anyone able to guess slugs could then enumerate every tenant on
the platform. So the permission class raises `NotFound` when the slug does not
resolve *or* the caller has no active membership, and returns `False` — a 403 — only
when the caller is a member who lacks the specific permission. The two cases are
genuinely different: one leaks existence, the other does not.

The class makes no decision of its own. It resolves the slug, calls
`domains.access.services.has_permission`, and translates the answer to HTTP.

- [ ] **Step 1: Write the failing permission-class test**

Create `backend/api/v1/tests/test_org_permissions.py`:

```python
"""The 404-versus-403 rule and per-endpoint permission enforcement.

These are API tests because they assert HTTP mechanics the domain cannot see.
The permission *rules* themselves are proven in domains/access.
"""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from domains.organizations import services
from domains.organizations.models import Membership, Organization

pytestmark = pytest.mark.django_db

User = get_user_model()

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


def _verified(email: str) -> object:
    user = User.objects.create_user(email=email, password="pw-12345")
    user.is_active = True
    user.email_verified_at = T0
    user.save()
    return user


@pytest.fixture
def owner() -> object:
    return _verified("owner@example.com")


@pytest.fixture
def org(owner: object) -> Organization:
    return services.create_organization(name="Acme", owner=owner, now=T0)


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def test_a_foreign_organization_is_404_not_403(
    client: APIClient, org: Organization
) -> None:
    """A 403 would confirm the organization exists and leak the slug namespace."""
    outsider = _verified("outsider@example.com")
    client.force_authenticate(user=outsider)

    response = client.get(f"/api/v1/orgs/{org.slug}/members/")

    assert response.status_code == 404


def test_a_nonexistent_organization_is_404(client: APIClient, owner: object) -> None:
    client.force_authenticate(user=owner)
    response = client.get("/api/v1/orgs/no-such-org/members/")
    assert response.status_code == 404


def test_the_two_404s_are_indistinguishable(
    client: APIClient, org: Organization
) -> None:
    outsider = _verified("outsider@example.com")
    client.force_authenticate(user=outsider)

    foreign = client.get(f"/api/v1/orgs/{org.slug}/members/")
    missing = client.get("/api/v1/orgs/no-such-org/members/")

    assert foreign.json() == missing.json()


def test_an_invited_member_is_also_404(client: APIClient, org: Organization) -> None:
    """An unaccepted invitation is not membership, so the org must stay hidden."""
    pending = _verified("pending@example.com")
    Membership.objects.create(
        user=pending,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.INVITED,
    )
    client.force_authenticate(user=pending)

    response = client.get(f"/api/v1/orgs/{org.slug}/members/")

    assert response.status_code == 404


def test_a_member_lacking_the_permission_is_403(
    client: APIClient, org: Organization
) -> None:
    member = _verified("member@example.com")
    Membership.objects.create(
        user=member,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )
    client.force_authenticate(user=member)

    response = client.post(
        f"/api/v1/orgs/{org.slug}/members/invite/",
        {"email": "new@example.com", "role_id": 1},
        format="json",
    )

    assert response.status_code == 403


def test_a_member_holding_the_permission_is_allowed(
    client: APIClient, org: Organization, owner: object
) -> None:
    client.force_authenticate(user=owner)
    response = client.get(f"/api/v1/orgs/{org.slug}/members/")
    assert response.status_code == 200


def test_an_anonymous_request_is_401(client: APIClient, org: Organization) -> None:
    response = client.get(f"/api/v1/orgs/{org.slug}/members/")
    assert response.status_code == 401
```

- [ ] **Step 2: Write the failing endpoint test**

Create `backend/api/v1/tests/test_org_endpoints.py`:

```python
"""The org-scoped endpoint surface. Views are thin, so these assert wiring and
status codes, not business rules."""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from domains.access import catalogue
from domains.organizations import services
from domains.organizations.models import Membership, Organization, Role

pytestmark = pytest.mark.django_db

User = get_user_model()

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


def _verified(email: str) -> object:
    user = User.objects.create_user(email=email, password="pw-12345")
    user.is_active = True
    user.email_verified_at = T0
    user.save()
    return user


@pytest.fixture
def owner() -> object:
    return _verified("owner@example.com")


@pytest.fixture
def org(owner: object) -> Organization:
    return services.create_organization(name="Acme", owner=owner, now=T0)


@pytest.fixture
def client(owner: object) -> APIClient:
    api = APIClient()
    api.force_authenticate(user=owner)
    return api


def test_the_catalogue_is_listable(client: APIClient) -> None:
    response = client.get("/api/v1/orgs/permissions/")
    assert response.status_code == 200
    returned = {row["permission"] for row in response.json()["permissions"]}
    assert returned == set(catalogue.ALL)


def test_listing_returns_only_my_active_organizations(
    client: APIClient, org: Organization
) -> None:
    other_owner = _verified("x@example.com")
    services.create_organization(name="Globex", owner=other_owner, now=T0)

    response = client.get("/api/v1/orgs/")

    assert response.status_code == 200
    assert [row["slug"] for row in response.json()["results"]] == [org.slug]


def test_creating_an_organization_makes_the_caller_owner(client: APIClient) -> None:
    response = client.post("/api/v1/orgs/", {"name": "New Co"}, format="json")

    assert response.status_code == 201
    assert response.json()["slug"] == "new-co"
    assert response.json()["permissions"] == sorted(catalogue.ALL)


def test_members_are_listable(client: APIClient, org: Organization) -> None:
    response = client.get(f"/api/v1/orgs/{org.slug}/members/")
    assert response.status_code == 200
    assert response.json()["results"][0]["email"] == "owner@example.com"


def test_inviting_a_member_returns_201(client: APIClient, org: Organization) -> None:
    role = services.system_role(organization=org, name=services.MEMBER)
    response = client.post(
        f"/api/v1/orgs/{org.slug}/members/invite/",
        {"email": "invitee@example.com", "role_id": role.pk},
        format="json",
    )

    assert response.status_code == 201
    assert response.json()["email"] == "invitee@example.com"


def test_removing_the_last_owner_is_a_domain_error_not_a_crash(
    client: APIClient, org: Organization, owner: object
) -> None:
    response = client.delete(f"/api/v1/orgs/{org.slug}/members/{owner.pk}/")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "last_owner_removal"


def test_a_member_can_be_removed(client: APIClient, org: Organization) -> None:
    member = _verified("member@example.com")
    Membership.objects.create(
        user=member,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )

    response = client.delete(f"/api/v1/orgs/{org.slug}/members/{member.pk}/")

    assert response.status_code == 204
    assert not Membership.objects.filter(organization=org, user=member).exists()


def test_a_role_can_be_assigned_to_a_member(
    client: APIClient, org: Organization
) -> None:
    member = _verified("member@example.com")
    Membership.objects.create(
        user=member,
        organization=org,
        role=services.system_role(organization=org, name=services.MEMBER),
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )
    admin_role = services.system_role(organization=org, name=services.ADMIN)

    response = client.put(
        f"/api/v1/orgs/{org.slug}/members/{member.pk}/role/",
        {"role_id": admin_role.pk},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["role"]["name"] == services.ADMIN


def test_roles_are_listable_with_their_permissions(
    client: APIClient, org: Organization
) -> None:
    response = client.get(f"/api/v1/orgs/{org.slug}/roles/")

    assert response.status_code == 200
    owner_row = next(r for r in response.json()["results"] if r["name"] == services.OWNER)
    assert set(owner_row["permissions"]) == set(catalogue.ALL)
    assert owner_row["is_system"] is True


def test_a_custom_role_can_be_created(client: APIClient, org: Organization) -> None:
    response = client.post(
        f"/api/v1/orgs/{org.slug}/roles/",
        {"name": "Editor", "permissions": ["org.view"], "description": "Reads."},
        format="json",
    )

    assert response.status_code == 201
    assert response.json()["is_system"] is False


def test_creating_a_role_with_an_unknown_permission_is_400(
    client: APIClient, org: Organization
) -> None:
    response = client.post(
        f"/api/v1/orgs/{org.slug}/roles/",
        {"name": "Editor", "permissions": ["org.nope"]},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "unknown_permission"


def test_a_custom_role_can_be_updated(client: APIClient, org: Organization) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])

    response = client.put(
        f"/api/v1/orgs/{org.slug}/roles/{role.pk}/",
        {"permissions": ["org.roles.view"]},
        format="json",
    )

    assert response.status_code == 200
    assert response.json()["permissions"] == ["org.roles.view"]


def test_a_system_role_cannot_be_updated_over_http(
    client: APIClient, org: Organization
) -> None:
    role = services.system_role(organization=org, name=services.OWNER)

    response = client.put(
        f"/api/v1/orgs/{org.slug}/roles/{role.pk}/",
        {"permissions": ["org.view"]},
        format="json",
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "system_role_immutable"


def test_a_custom_role_can_be_deleted(client: APIClient, org: Organization) -> None:
    role = services.create_role(organization=org, name="Editor", permissions=["org.view"])
    response = client.delete(f"/api/v1/orgs/{org.slug}/roles/{role.pk}/")
    assert response.status_code == 204
    assert not Role.objects.filter(pk=role.pk).exists()


def test_a_role_from_another_organization_is_404(
    client: APIClient, org: Organization
) -> None:
    other_owner = _verified("x@example.com")
    other = services.create_organization(name="Globex", owner=other_owner, now=T0)
    foreign = services.system_role(organization=other, name=services.MEMBER)

    response = client.delete(f"/api/v1/orgs/{org.slug}/roles/{foreign.pk}/")

    assert response.status_code == 404
```

- [ ] **Step 3: Run both tests to verify they fail**

```bash
docker compose run --rm backend pytest api/v1/tests/test_org_permissions.py api/v1/tests/test_org_endpoints.py -v
```

Expected: every test fails with 404 from Django's URL resolver — `/api/v1/orgs/`
is not routed yet.

- [ ] **Step 4: Write the permission class**

Create `backend/api/v1/permissions.py`:

```python
"""Authorization adapters.

This module makes no authorization decisions. It resolves the organization from
the URL, asks domains.access.services, and translates the answer into HTTP. Every
rule it enforces is proven by a unit test in domains/access that never builds a
request.

The 404-versus-403 distinction is the one piece of judgement here, and it is a
delivery concern rather than a business rule: a 403 for an organization the
caller does not belong to would confirm that the organization exists, turning
slug guessing into tenant enumeration. So a caller who is not an active member
sees exactly what they would see for an organization that was never created.
"""

from __future__ import annotations

from rest_framework.exceptions import NotFound
from rest_framework.permissions import BasePermission
from rest_framework.request import Request
from rest_framework.views import APIView

from domains.access import services as access_services
from domains.organizations.models import Organization

_ORG_ATTR = "_resolved_organization"


def get_organization(request: Request) -> Organization:
    """Return the organization HasOrgPermission already resolved for this request.

    Resolved once by the permission class and reused by the view, so a request
    never hits the database twice for the same row and a view can never
    accidentally look up a *different* organization than the one that was
    authorized.
    """
    organization = getattr(request, _ORG_ATTR, None)
    if organization is None:  # pragma: no cover - a routing/config mistake, not a path
        raise NotFound("Organization not found.")
    return organization


def _resolve(request: Request, view: APIView) -> Organization:
    """Find the organization for this request, or 404.

    Non-membership and non-existence collapse to the same NotFound deliberately.
    """
    slug = view.kwargs.get("slug")
    if not slug:  # pragma: no cover - a routing mistake, not a request path
        raise NotFound("Organization not found.")

    organization = Organization.objects.filter(slug=slug).first()
    if organization is None:
        raise NotFound("Organization not found.")

    membership_exists = organization.memberships.filter(
        user=request.user,
        status="active",
    ).exists()
    if not membership_exists:
        raise NotFound("Organization not found.")

    setattr(request, _ORG_ATTR, organization)
    return organization


def HasOrgPermission(required_permission: str) -> type[BasePermission]:  # noqa: N802
    """Build a DRF permission class requiring one catalogue permission.

    A factory returning a *class*, not a configured instance, because DRF's
    APIView.get_permissions instantiates every entry in permission_classes — an
    instance placed there would be called, not used.
    """

    class _HasOrgPermission(BasePermission):
        permission = required_permission

        def has_permission(self, request: Request, view: APIView) -> bool:
            if not request.user or not request.user.is_authenticated:
                return False

            organization = _resolve(request, view)
            return access_services.has_permission(
                user=request.user,
                organization=organization,
                permission=self.permission,
            )

    _HasOrgPermission.__name__ = f"HasOrgPermission_{required_permission}"
    return _HasOrgPermission
```

- [ ] **Step 5: Write the serializers**

Create `backend/api/v1/orgs/__init__.py` (empty) and
`backend/api/v1/orgs/serializers.py`:

```python
"""Wire shapes for the org endpoints. They shape data; they decide nothing."""

from __future__ import annotations

from rest_framework import serializers


class PermissionSerializer(serializers.Serializer):
    permission = serializers.CharField()
    label = serializers.CharField()


class RoleSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    description = serializers.CharField()
    is_system = serializers.BooleanField()
    permissions = serializers.ListField(child=serializers.CharField())


class OrganizationSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    slug = serializers.CharField()
    created_at = serializers.DateTimeField()
    permissions = serializers.ListField(child=serializers.CharField())


class MemberSerializer(serializers.Serializer):
    user_id = serializers.IntegerField()
    email = serializers.EmailField()
    status = serializers.CharField()
    joined_at = serializers.DateTimeField(allow_null=True)
    role = RoleSerializer()


class InvitationSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    email = serializers.EmailField()
    expires_at = serializers.DateTimeField()
    role = RoleSerializer()


class CreateOrganizationSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=200)


class InviteMemberSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role_id = serializers.IntegerField()


class AssignRoleSerializer(serializers.Serializer):
    role_id = serializers.IntegerField()


class CreateRoleSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=100)
    description = serializers.CharField(required=False, allow_blank=True, default="")
    permissions = serializers.ListField(child=serializers.CharField(), allow_empty=True)


class UpdateRoleSerializer(serializers.Serializer):
    permissions = serializers.ListField(child=serializers.CharField(), allow_empty=True)
```

- [ ] **Step 6: Write the views**

Create `backend/api/v1/orgs/views.py`:

```python
"""Org-scoped delivery.

Views orchestrate: they resolve the organization the permission class already
authorized, call a domain service, and serialise the result. There is no `if`
here expressing a business rule — the last-owner rule, system-role immutability,
and permission validation all live in domains/ and surface as exceptions the
error envelope translates.

The email sender is wired here, at the delivery layer, and passed into the domain
service. That is the provider boundary: swapping the adapter never touches
domains/organizations.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from api.v1.permissions import HasOrgPermission, get_organization
from domains.access import catalogue
from domains.access import services as access_services
from domains.organizations import services as org_services
from domains.organizations.models import Membership, Organization, Role, RolePermission
from integrations.email import get_email_sender

from .serializers import (
    AssignRoleSerializer,
    CreateOrganizationSerializer,
    CreateRoleSerializer,
    InvitationSerializer,
    InviteMemberSerializer,
    MemberSerializer,
    OrganizationSerializer,
    PermissionSerializer,
    RoleSerializer,
    UpdateRoleSerializer,
)

INVITE_URL = "/invitations/accept"


def _role_payload(role: Role) -> dict[str, object]:
    return {
        "id": role.pk,
        "name": role.name,
        "description": role.description,
        "is_system": role.is_system,
        "permissions": sorted(
            RolePermission.objects.filter(role=role).values_list("permission", flat=True)
        ),
    }


def _org_payload(organization: Organization, request: Request) -> dict[str, object]:
    return {
        "id": organization.pk,
        "name": organization.name,
        "slug": organization.slug,
        "created_at": organization.created_at,
        "permissions": sorted(
            access_services.resolve_permissions(
                user=request.user, organization=organization
            )
        ),
    }


def _member_payload(membership: Membership) -> dict[str, object]:
    return {
        "user_id": membership.user_id,
        "email": membership.user.email,
        "status": membership.status,
        "joined_at": membership.joined_at,
        "role": _role_payload(membership.role),
    }


def _own_role(organization: Organization, role_id: int) -> Role:
    """Fetch a role, 404ing if it belongs to another organization.

    404 rather than 403 for the same reason a foreign organization is 404: a
    distinguishable response would confirm that some other tenant owns that id.
    """
    role = Role.objects.filter(organization=organization, pk=role_id).first()
    if role is None:
        raise NotFound("Role not found.")
    return role


class PermissionCatalogueView(APIView):
    """List the permissions a role may hold. Renders the role editor's checkboxes."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        rows = [
            {"permission": permission, "label": label}
            for permission, label in sorted(catalogue.PERMISSIONS.items())
        ]
        return Response({"permissions": PermissionSerializer(rows, many=True).data})


class OrganizationListCreateView(GenericAPIView):
    """The caller's organizations, and the creation of a new one.

    Not org-scoped: there is no slug yet, so HasOrgPermission does not apply.
    Anyone authenticated may create an organization — they become its Owner.
    """

    permission_classes = [IsAuthenticated]
    serializer_class = OrganizationSerializer

    def get(self, request: Request) -> Response:
        memberships = (
            Membership.objects.filter(
                user=request.user, status=Membership.Status.ACTIVE
            )
            .select_related("organization")
            .order_by("organization__name")
        )
        page = self.paginate_queryset(memberships)
        assert page is not None
        payload = [_org_payload(m.organization, request) for m in page]
        return self.get_paginated_response(OrganizationSerializer(payload, many=True).data)

    def post(self, request: Request) -> Response:
        form = CreateOrganizationSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        organization = org_services.create_organization(
            name=form.validated_data["name"],
            owner=request.user,
            now=timezone.now(),
        )
        return Response(
            OrganizationSerializer(_org_payload(organization, request)).data,
            status=status.HTTP_201_CREATED,
        )


class OrganizationDetailView(APIView):
    permission_classes = [HasOrgPermission(catalogue.ORG_VIEW)]

    def get(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        return Response(OrganizationSerializer(_org_payload(organization, request)).data)


class MemberListView(GenericAPIView):
    permission_classes = [HasOrgPermission(catalogue.ORG_MEMBERS_VIEW)]
    serializer_class = MemberSerializer

    def get(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        memberships = (
            Membership.objects.filter(organization=organization)
            .select_related("user", "role")
            .order_by("user__email")
        )
        page = self.paginate_queryset(memberships)
        assert page is not None
        payload = [_member_payload(m) for m in page]
        return self.get_paginated_response(MemberSerializer(payload, many=True).data)


class MemberInviteView(APIView):
    permission_classes = [HasOrgPermission(catalogue.ORG_MEMBERS_INVITE)]

    def post(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        form = InviteMemberSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        role = _own_role(organization, form.validated_data["role_id"])

        invitation = org_services.invite_member(
            organization=organization,
            email=form.validated_data["email"],
            role=role,
            invited_by=request.user,
            send_email=get_email_sender(),
            now=timezone.now(),
            invite_url=request.build_absolute_uri(INVITE_URL),
        )
        payload = {
            "id": invitation.pk,
            "email": invitation.email,
            "expires_at": invitation.expires_at,
            "role": _role_payload(role),
        }
        return Response(
            InvitationSerializer(payload).data, status=status.HTTP_201_CREATED
        )


class MemberRemoveView(APIView):
    permission_classes = [HasOrgPermission(catalogue.ORG_MEMBERS_REMOVE)]

    def delete(self, request: Request, slug: str, user_id: int) -> Response:
        organization = get_organization(request)
        user = get_user_model().objects.filter(pk=user_id).first()
        if user is None:
            raise NotFound("Member not found.")

        org_services.remove_member(organization=organization, user=user)
        return Response(status=status.HTTP_204_NO_CONTENT)


class MemberRoleView(APIView):
    """Assign a role to a member.

    Gated on org.roles.manage rather than a member permission: deciding what a
    role means and deciding who holds it are the same power, and splitting them
    would let someone without org.roles.manage grant themselves Owner.
    """

    permission_classes = [HasOrgPermission(catalogue.ORG_ROLES_MANAGE)]

    def put(self, request: Request, slug: str, user_id: int) -> Response:
        organization = get_organization(request)
        form = AssignRoleSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        user = get_user_model().objects.filter(pk=user_id).first()
        if user is None:
            raise NotFound("Member not found.")
        role = _own_role(organization, form.validated_data["role_id"])

        membership = org_services.assign_role(
            organization=organization, user=user, role=role
        )
        return Response(MemberSerializer(_member_payload(membership)).data)


class RoleListView(GenericAPIView):
    serializer_class = RoleSerializer

    def get_permissions(self) -> list[object]:
        required = (
            catalogue.ORG_ROLES_MANAGE
            if self.request.method == "POST"
            else catalogue.ORG_ROLES_VIEW
        )
        return [HasOrgPermission(required)()]

    def get(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        roles = Role.objects.filter(organization=organization).order_by("name")
        page = self.paginate_queryset(roles)
        assert page is not None
        payload = [_role_payload(role) for role in page]
        return self.get_paginated_response(RoleSerializer(payload, many=True).data)

    def post(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        form = CreateRoleSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        role = org_services.create_role(
            organization=organization,
            name=form.validated_data["name"],
            permissions=form.validated_data["permissions"],
            description=form.validated_data["description"],
        )
        return Response(RoleSerializer(_role_payload(role)).data, status=status.HTTP_201_CREATED)


class RoleDetailView(APIView):
    permission_classes = [HasOrgPermission(catalogue.ORG_ROLES_MANAGE)]

    def put(self, request: Request, slug: str, role_id: int) -> Response:
        organization = get_organization(request)
        role = _own_role(organization, role_id)
        form = UpdateRoleSerializer(data=request.data)
        form.is_valid(raise_exception=True)

        org_services.set_role_permissions(
            role=role, permissions=form.validated_data["permissions"]
        )
        return Response(RoleSerializer(_role_payload(role)).data)

    def delete(self, request: Request, slug: str, role_id: int) -> Response:
        organization = get_organization(request)
        role = _own_role(organization, role_id)
        org_services.delete_role(role=role)
        return Response(status=status.HTTP_204_NO_CONTENT)
```

- [ ] **Step 7: Write the URLs**

Create `backend/api/v1/orgs/urls.py`:

```python
from django.urls import path

from .views import (
    MemberInviteView,
    MemberListView,
    MemberRemoveView,
    MemberRoleView,
    OrganizationDetailView,
    OrganizationListCreateView,
    PermissionCatalogueView,
    RoleDetailView,
    RoleListView,
)

app_name = "orgs"

# `permissions/` is declared before `<slug:slug>/` on purpose: Django matches in
# order, and a slug pattern would otherwise swallow the literal path.
urlpatterns = [
    path("", OrganizationListCreateView.as_view(), name="list-create"),
    path("permissions/", PermissionCatalogueView.as_view(), name="permission-catalogue"),
    path("<slug:slug>/", OrganizationDetailView.as_view(), name="detail"),
    path("<slug:slug>/members/", MemberListView.as_view(), name="member-list"),
    path("<slug:slug>/members/invite/", MemberInviteView.as_view(), name="member-invite"),
    path("<slug:slug>/members/<int:user_id>/", MemberRemoveView.as_view(), name="member-remove"),
    path(
        "<slug:slug>/members/<int:user_id>/role/",
        MemberRoleView.as_view(),
        name="member-role",
    ),
    path("<slug:slug>/roles/", RoleListView.as_view(), name="role-list"),
    path("<slug:slug>/roles/<int:role_id>/", RoleDetailView.as_view(), name="role-detail"),
]
```

Then modify `backend/api/v1/urls.py` to mount it, keeping the auth routes Task 8
added:

```python
from django.urls import include, path

from .views import HealthView

app_name = "v1"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("auth/", include("api.v1.auth.urls")),
    path("orgs/", include("api.v1.orgs.urls")),
]
```

- [ ] **Step 8: Teach the error envelope the organizations exceptions**

In `backend/api/v1/errors.py` (Task 6), extend the domain-exception mapping with
the organizations errors so they surface as envelopes rather than 500s. Add the
imports:

```python
from domains.access.catalogue import UnknownPermission
from domains.organizations.errors import (
    AlreadyAMember,
    InvalidInvitation,
    LastOwnerRemoval,
    NotAMember,
    RoleInUse,
    SystemRoleImmutable,
)
```

and these entries to the mapping table Task 6 established, keeping its existing
`{exception: (status, code)}` shape:

```python
    # 409 Conflict, not 400: the request is well-formed and the caller is
    # authorized. The refusal is about the state of the organization, which is
    # what a client needs to distinguish in order to explain it to a human.
    LastOwnerRemoval: (status.HTTP_409_CONFLICT, "last_owner_removal"),
    SystemRoleImmutable: (status.HTTP_409_CONFLICT, "system_role_immutable"),
    RoleInUse: (status.HTTP_409_CONFLICT, "role_in_use"),
    AlreadyAMember: (status.HTTP_409_CONFLICT, "already_a_member"),
    InvalidInvitation: (status.HTTP_400_BAD_REQUEST, "invalid_invitation"),
    NotAMember: (status.HTTP_404_NOT_FOUND, "not_a_member"),
    UnknownPermission: (status.HTTP_400_BAD_REQUEST, "unknown_permission"),
```

- [ ] **Step 9: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest api/v1/tests/test_org_permissions.py api/v1/tests/test_org_endpoints.py -v
```

Expected: 22 passed (7 permission, 15 endpoint).

- [ ] **Step 10: Run the full gate**

```bash
bash scripts/test.sh
```

Expected: `All checks passed.` The architecture test must still pass:
`api/v1/permissions.py` imports `domains`, which is the allowed direction —
nothing in `domains/` gained an import of `rest_framework`.

- [ ] **Step 11: Commit**

```bash
git add backend/api backend/domains
git commit -m "feat: add HasOrgPermission and org-scoped member and role endpoints"
```

---

### Task 15: Registration creates an organization

**Files:**
- Create: `backend/api/v1/auth/registration.py`
- Create: `backend/api/v1/tests/test_registration_creates_org.py`
- Create: `backend/domains/organizations/tests/test_conversion.py`
- Modify: `backend/api/v1/auth/views.py`, `backend/domains/organizations/services.py`

**Interfaces:**
- Consumes: `domains.accounts.services.register_user` (Task 3),
  `domains.organizations.services.create_organization` (Task 12),
  `domains.organizations.services.accept_invitation` (Task 13).
- Produces:
  - `domains.organizations.services.pending_invitations(*, email, now) -> list[Invitation]`
  - `domains.organizations.services.convert_pending_invitations(*, user, now) -> list[Membership]`
  - `domains.organizations.services.default_organization_name(email: str) -> str`
  - `api.v1.auth.registration.register_with_organization(*, email, password, send_email, now, verification_url) -> RegistrationResult`

**Why the orchestration lives in the delivery layer.**

Spec §5 requires that registration also create an organization. The obvious
implementation — calling `create_organization` from inside
`domains.accounts.services.register_user` — is the wrong one, for two reasons:

1. It would make `domains/accounts` import `domains/organizations`, welding identity
   to tenancy. `domains/organizations` already imports `domains/accounts` (for
   `hash_token` and `EmailSender`), so the reverse import creates a genuine circular
   dependency between two domains that are supposed to be independently testable.
2. "A new user gets their own organization" is a *product* policy, not an identity
   rule. A generated product that does invite-only onboarding, or that puts everyone
   in one shared tenant, must be able to change it without touching registration.

So both domain calls are orchestrated together at the delivery layer, in
`api/v1/auth/registration.py`. Each domain service stays single-purpose and
independently testable; the composition is one small, obvious, replaceable module.
This is the same reasoning that keeps JWT issuance out of `domains/accounts`.

**The invitation case.** A registrant with a pending invitation is joining someone
else's organization, not founding one. Creating an org for them anyway would leave
every invited user with a stray empty tenant on their first login. So: convert
pending invitations if there are any, and create an organization only if there are
none.

- [ ] **Step 1: Write the failing conversion test**

Create `backend/domains/organizations/tests/test_conversion.py`:

```python
"""Converting invitations that were issued before the recipient had an account."""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.base_user import AbstractBaseUser

from domains.accounts.tests.conftest import FakeEmailSender
from domains.organizations import services
from domains.organizations.models import Membership, Organization

from .conftest import T0

pytestmark = pytest.mark.django_db

User = get_user_model()

INVITE_URL = "https://app.example.com/invitations/accept"


def _invite(
    org: Organization,
    owner: AbstractBaseUser,
    email: str = "invitee@example.com",
    now: dt.datetime = T0,
) -> None:
    services.invite_member(
        organization=org,
        email=email,
        role=services.system_role(organization=org, name=services.MEMBER),
        invited_by=owner,
        send_email=FakeEmailSender(),
        now=now,
        invite_url=INVITE_URL,
    )


def test_no_invitations_converts_to_nothing() -> None:
    user = User.objects.create_user(email="solo@example.com", password="pw-12345")
    assert services.convert_pending_invitations(user=user, now=T0) == []


def test_a_pending_invitation_becomes_an_active_membership(
    org: Organization, owner: AbstractBaseUser
) -> None:
    _invite(org, owner)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")

    memberships = services.convert_pending_invitations(user=user, now=T0)

    assert len(memberships) == 1
    assert memberships[0].organization == org
    assert memberships[0].status == Membership.Status.ACTIVE
    assert memberships[0].joined_at == T0


def test_conversion_does_not_require_the_raw_token(
    org: Organization, owner: AbstractBaseUser
) -> None:
    """Registering with the invited address *is* the proof of control — the
    verification email that follows goes to that same address."""
    _invite(org, owner)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")

    services.convert_pending_invitations(user=user, now=T0)

    assert Membership.objects.filter(organization=org, user=user).exists()


def test_invitations_from_several_organizations_all_convert(
    org: Organization, owner: AbstractBaseUser
) -> None:
    second_owner = User.objects.create_user(email="x@example.com", password="pw-12345")
    second = services.create_organization(name="Globex", owner=second_owner, now=T0)
    _invite(org, owner)
    _invite(second, second_owner)

    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    memberships = services.convert_pending_invitations(user=user, now=T0)

    assert {m.organization_id for m in memberships} == {org.pk, second.pk}


def test_an_expired_invitation_does_not_convert(
    org: Organization, owner: AbstractBaseUser
) -> None:
    _invite(org, owner)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")
    too_late = T0 + services.INVITATION_LIFETIME + dt.timedelta(seconds=1)

    assert services.convert_pending_invitations(user=user, now=too_late) == []


def test_conversion_is_idempotent(org: Organization, owner: AbstractBaseUser) -> None:
    _invite(org, owner)
    user = User.objects.create_user(email="invitee@example.com", password="pw-12345")

    services.convert_pending_invitations(user=user, now=T0)
    assert services.convert_pending_invitations(user=user, now=T0) == []


def test_a_default_organization_name_is_derived_from_the_address() -> None:
    assert services.default_organization_name("ada@example.com") == "ada's organization"
```

- [ ] **Step 2: Write the failing registration test**

Create `backend/api/v1/tests/test_registration_creates_org.py`:

```python
"""Registration's tenancy side effects, asserted at the layer that composes them."""

import datetime as dt

import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

from domains.accounts.tests.conftest import FakeEmailSender
from domains.organizations import services
from domains.organizations.models import Invitation, Membership, Organization

pytestmark = pytest.mark.django_db

User = get_user_model()

T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def _register(client: APIClient, email: str = "new@example.com") -> object:
    return client.post(
        "/api/v1/auth/register/",
        {"email": email, "password": "pw-longenough-12345"},
        format="json",
    )


def test_registration_creates_an_organization(client: APIClient) -> None:
    response = _register(client)

    assert response.status_code == 201
    user = User.objects.get(email="new@example.com")
    membership = Membership.objects.get(user=user)
    assert membership.status == Membership.Status.ACTIVE
    assert membership.role.name == services.OWNER


def test_the_organization_is_named_after_the_registrant(client: APIClient) -> None:
    _register(client, email="ada@example.com")
    assert Organization.objects.get().name == "ada's organization"


def test_two_registrants_with_the_same_local_part_get_distinct_slugs(
    client: APIClient,
) -> None:
    _register(client, email="ada@example.com")
    _register(client, email="ada@other.example.com")
    assert Organization.objects.count() == 2
    assert len(set(Organization.objects.values_list("slug", flat=True))) == 2


def test_a_failed_registration_creates_no_organization(client: APIClient) -> None:
    _register(client)
    before = Organization.objects.count()

    response = _register(client)

    assert response.status_code == 409
    assert Organization.objects.count() == before


def test_registering_with_a_pending_invitation_joins_that_organization(
    client: APIClient,
) -> None:
    owner = User.objects.create_user(email="owner@example.com", password="pw-12345")
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    services.invite_member(
        organization=org,
        email="invitee@example.com",
        role=services.system_role(organization=org, name=services.MEMBER),
        invited_by=owner,
        send_email=FakeEmailSender(),
        now=T0,
        invite_url="https://app.example.com/invitations/accept",
    )

    response = _register(client, email="invitee@example.com")

    assert response.status_code == 201
    user = User.objects.get(email="invitee@example.com")
    membership = Membership.objects.get(user=user)
    assert membership.organization == org
    assert membership.role.name == services.MEMBER


def test_an_invited_registrant_gets_no_organization_of_their_own(
    client: APIClient,
) -> None:
    """Otherwise every invited user starts with a stray empty tenant."""
    owner = User.objects.create_user(email="owner@example.com", password="pw-12345")
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    services.invite_member(
        organization=org,
        email="invitee@example.com",
        role=services.system_role(organization=org, name=services.MEMBER),
        invited_by=owner,
        send_email=FakeEmailSender(),
        now=T0,
        invite_url="https://app.example.com/invitations/accept",
    )

    _register(client, email="invitee@example.com")

    assert Organization.objects.count() == 1
    assert Invitation.objects.get().accepted_at is not None
```

- [ ] **Step 3: Run both tests to verify they fail**

```bash
docker compose run --rm backend pytest domains/organizations/tests/test_conversion.py api/v1/tests/test_registration_creates_org.py -v
```

Expected: `AttributeError: module 'domains.organizations.services' has no attribute
'convert_pending_invitations'`, and the API tests failing because registration
creates no `Membership`.

- [ ] **Step 4: Extend the organizations services**

Append to `backend/domains/organizations/services.py`:

```python
def default_organization_name(email: str) -> str:
    """Name a personal organization from an address.

    Nothing better is available at registration — the form asks for an email and
    a password, and asking for an organization name up front is a conversion tax
    on a user who does not yet know what the product is. The name is editable
    afterwards, so the only requirement is that it be recognisable.
    """
    local_part = _normalise_email(email).split("@")[0]
    return f"{local_part}'s organization"


def pending_invitations(*, email: str, now: dt.datetime) -> list[Invitation]:
    """Every live invitation issued to this address."""
    return list(
        Invitation.objects.filter(
            email=_normalise_email(email),
            accepted_at__isnull=True,
            expires_at__gt=now,
        ).select_related("organization", "role")
    )


@transaction.atomic
def convert_pending_invitations(
    *,
    user: AbstractBaseUser,
    now: dt.datetime,
) -> list[Membership]:
    """Turn every live invitation for this user's address into a membership.

    Called when an invited address registers. No token is required here, and that
    is deliberate rather than lax: registering with the invited address is
    already control of that address, and the verification email that follows
    proves it before the account can be used at all. Requiring the emailed token
    as well would strand anyone who clicked "register" instead of the invite
    link.
    """
    memberships: list[Membership] = []
    for invitation in pending_invitations(email=getattr(user, "email", ""), now=now):
        membership, _ = Membership.objects.update_or_create(
            organization=invitation.organization,
            user=user,
            defaults={
                "role": invitation.role,
                "status": Membership.Status.ACTIVE,
                "joined_at": now,
            },
        )
        invitation.accepted_at = now
        invitation.save(update_fields=["accepted_at"])
        memberships.append(membership)
    return memberships
```

- [ ] **Step 5: Write the delivery-layer orchestration**

Create `backend/api/v1/auth/registration.py`:

```python
"""Composing registration's two domain calls.

Registration touches two domains: domains/accounts creates the person, and
domains/organizations gives them somewhere to be. Neither calls the other —
domains/accounts must not import domains/organizations, because "every new user
gets their own organization" is a product policy, not an identity rule, and
because domains/organizations already imports domains/accounts, so the reverse
import would be a genuine cycle between two domains that are meant to be
independently testable.

So the composition lives here, at the delivery layer, where composition belongs.
A generated product that does invite-only onboarding, or that puts everyone in a
single shared tenant, replaces this one small module and leaves both domains
alone.

This module still makes no business decisions. "Convert invitations if there are
any, otherwise create an organization" is a policy statement about which domain
call to make, and every rule inside either call is enforced by the domain.
"""

from __future__ import annotations

import dataclasses
import datetime as dt

from django.contrib.auth.base_user import AbstractBaseUser
from django.db import transaction

from domains.accounts import services as accounts_services
from domains.accounts.ports import EmailSender
from domains.organizations import services as org_services
from domains.organizations.models import Membership


@dataclasses.dataclass(frozen=True)
class RegistrationResult:
    """The new user and the memberships they landed in."""

    user: AbstractBaseUser
    memberships: list[Membership]


@transaction.atomic
def register_with_organization(
    *,
    email: str,
    password: str,
    send_email: EmailSender,
    now: dt.datetime,
    verification_url: str,
) -> RegistrationResult:
    """Register a user, then place them in an organization.

    One transaction: a user who exists without any organization cannot see a
    single org-scoped endpoint, so a half-applied registration is worse than a
    failed one.

    A registrant with a live invitation is joining someone else's organization,
    not founding one — creating one anyway would leave every invited user with a
    stray empty tenant on their first login.
    """
    user = accounts_services.register_user(
        email=email,
        password=password,
        send_email=send_email,
        now=now,
        verification_url=verification_url,
    )

    memberships = org_services.convert_pending_invitations(user=user, now=now)
    if not memberships:
        organization = org_services.create_organization(
            name=org_services.default_organization_name(email),
            owner=user,
            now=now,
        )
        memberships = list(Membership.objects.filter(organization=organization, user=user))

    return RegistrationResult(user=user, memberships=memberships)
```

- [ ] **Step 6: Point the register endpoint at it**

In `backend/api/v1/auth/views.py`, `RegisterView.post` currently calls
`domains.accounts.services.register_user` directly (Task 8). Replace that single
call with the orchestrator, leaving Task 8's serializer, throttle, and response
shape untouched. Add the import:

```python
from api.v1.auth.registration import register_with_organization
```

and replace the service call in `RegisterView.post`:

```python
        result = register_with_organization(
            email=form.validated_data["email"],
            password=form.validated_data["password"],
            send_email=get_email_sender(),
            now=timezone.now(),
            verification_url=request.build_absolute_uri(VERIFICATION_URL),
        )
        user = result.user
```

If Task 8 bound the created user to a different local name, keep Task 8's name and
assign `result.user` to it — nothing else in the view changes.

- [ ] **Step 7: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest domains/organizations/tests/test_conversion.py api/v1/tests/test_registration_creates_org.py -v
```

Expected: 13 passed (7 conversion, 6 registration).

- [ ] **Step 8: Confirm the layering did not regress**

```bash
docker compose run --rm backend pytest tests/test_architecture.py -v
docker compose run --rm backend python -c "import ast,pathlib; src=pathlib.Path('domains/accounts').rglob('*.py'); bad=[str(p) for p in src if 'domains.organizations' in p.read_text(encoding='utf-8')]; print('accounts -> organizations imports:', bad); assert not bad"
```

Expected: architecture tests pass, and
`accounts -> organizations imports: []`. If that list is non-empty, the
orchestration leaked into the wrong layer — move it back into
`api/v1/auth/registration.py`.

- [ ] **Step 9: Run the full gate**

```bash
bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 10: Commit**

```bash
git add backend/api backend/domains
git commit -m "feat: place new registrants in an organization or their pending invitation"
```

---

### Task 15a: `/auth/me/` returns organization context

**Files:**
- Modify: `backend/api/v1/auth/serializers.py` (`user_payload`)
- Modify: `backend/api/v1/auth/views.py` (`MeView`)
- Create: `backend/api/v1/auth/tests/test_me_context.py`

**Interfaces:**
- Consumes: `domains.access.services.resolve_permissions` (Task 11),
  `domains.organizations.models.Membership` (Task 10), `user_payload` and
  `MeView` (Task 8).
- Produces: `GET /api/v1/auth/me/` and
  `GET /api/v1/auth/me/?organization=<slug>` returning
  `{"id", "email", "is_verified", "date_joined", "memberships": [...],
  "active_organization": {...} | null, "permissions": [...]}`.

**Why this is its own task.** Task 8 built `MeView` before organizations
existed, so it returns the user alone. The entire frontend — `AuthProvider`,
`usePermission`, and the organization switcher — depends on this endpoint also
carrying memberships, the active organization, and the resolved permission list.
Without this task Part C has nothing to hydrate from.

**Why a query parameter.** Org-scoped *resources* take the slug in the path
(spec §3). But `/auth/me/` is not an org-scoped resource — it is the session
itself, and it must answer "which orgs do I belong to" before any slug is known.
The `?organization=` parameter selects which membership the returned
`permissions` list is resolved against, so the switcher can rescope without a
second endpoint. Omitting it falls back to the user's first active membership.

The returned `permissions` list is a **UX convenience only**. Every org-scoped
endpoint re-derives permissions server-side through `HasOrgPermission` (Task 14).
Nothing is trusted because it appeared here.

- [ ] **Step 1: Write the failing test**

Create `backend/api/v1/auth/tests/test_me_context.py`:

```python
"""/auth/me/ carries the session's organization context."""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from domains.access import catalogue
from domains.organizations import services
from domains.organizations.models import Membership

from .conftest import T0, verified_user

pytestmark = pytest.mark.django_db


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def test_me_lists_active_memberships(client: APIClient) -> None:
    owner = verified_user("owner@example.com")
    services.create_organization(name="Acme", owner=owner, now=T0)
    client.force_authenticate(user=owner)

    body = client.get("/api/v1/auth/me/").json()

    assert [m["slug"] for m in body["memberships"]] == ["acme"]
    assert body["active_organization"]["slug"] == "acme"


def test_me_resolves_permissions_for_the_active_organization(client: APIClient) -> None:
    owner = verified_user("owner@example.com")
    services.create_organization(name="Acme", owner=owner, now=T0)
    client.force_authenticate(user=owner)

    body = client.get("/api/v1/auth/me/").json()

    assert set(body["permissions"]) == set(catalogue.ALL), "an Owner holds everything"


def test_the_organization_parameter_rescopes_permissions(client: APIClient) -> None:
    user = verified_user("person@example.com")
    services.create_organization(name="Acme", owner=user, now=T0)

    other_owner = verified_user("boss@example.com")
    globex = services.create_organization(name="Globex", owner=other_owner, now=T0)
    member_role = globex.roles.get(name="Member")
    Membership.objects.create(
        user=user,
        organization=globex,
        role=member_role,
        status=Membership.Status.ACTIVE,
        joined_at=T0,
    )
    client.force_authenticate(user=user)

    acme = client.get("/api/v1/auth/me/?organization=acme").json()
    globex_body = client.get("/api/v1/auth/me/?organization=globex").json()

    assert acme["active_organization"]["slug"] == "acme"
    assert set(acme["permissions"]) == set(catalogue.ALL)
    assert globex_body["active_organization"]["slug"] == "globex"
    assert "org.delete" not in globex_body["permissions"], "a Member is not an Owner"


def test_an_organization_i_do_not_belong_to_is_not_found(client: APIClient) -> None:
    user = verified_user("person@example.com")
    services.create_organization(name="Acme", owner=user, now=T0)
    other_owner = verified_user("boss@example.com")
    services.create_organization(name="Globex", owner=other_owner, now=T0)
    client.force_authenticate(user=user)

    response = client.get("/api/v1/auth/me/?organization=globex")

    # 404, not 403 — consistent with HasOrgPermission (spec §3). A 403 would
    # confirm that an organization with this slug exists.
    assert response.status_code == 404


def test_a_user_with_no_organization_gets_nulls(client: APIClient) -> None:
    user = verified_user("solo@example.com")
    client.force_authenticate(user=user)

    body = client.get("/api/v1/auth/me/").json()

    assert body["memberships"] == []
    assert body["active_organization"] is None
    assert body["permissions"] == []


def test_an_invited_membership_is_not_active(client: APIClient) -> None:
    owner = verified_user("owner@example.com")
    org = services.create_organization(name="Acme", owner=owner, now=T0)
    invitee = verified_user("invitee@example.com")
    Membership.objects.create(
        user=invitee,
        organization=org,
        role=org.roles.get(name="Member"),
        status=Membership.Status.INVITED,
        joined_at=T0,
    )
    client.force_authenticate(user=invitee)

    body = client.get("/api/v1/auth/me/").json()

    assert body["memberships"] == [], "an unaccepted invitation is not membership"
    assert body["permissions"] == []
```

- [ ] **Step 2: Run the test to verify it fails**

```bash
docker compose run --rm backend pytest api/v1/auth/tests/test_me_context.py -v
```

Expected: `KeyError: 'memberships'` — `user_payload` returns only user fields.

- [ ] **Step 3: Extend the payload builder**

Replace `user_payload` in `backend/api/v1/auth/serializers.py`:

```python
def user_payload(user: Any, *, organization: Any = None, permissions: frozenset[str] | None = None) -> dict[str, Any]:
    """Serialise a domain User, plus the organization context of this session.

    The permissions list is a UX convenience for hiding controls. Every
    org-scoped endpoint independently re-derives permissions through
    HasOrgPermission — nothing is trusted because it appeared in this payload.
    """
    memberships = (
        Membership.objects.filter(user=user, status=Membership.Status.ACTIVE)
        .select_related("organization", "role")
        .order_by("organization__name")
    )
    return {
        "id": user.pk,
        "email": user.email,
        "is_verified": user.is_verified,
        "date_joined": user.date_joined,
        "memberships": [
            {
                "slug": m.organization.slug,
                "name": m.organization.name,
                "role": m.role.name,
            }
            for m in memberships
        ],
        "active_organization": (
            None
            if organization is None
            else {"slug": organization.slug, "name": organization.name}
        ),
        "permissions": sorted(permissions or frozenset()),
    }
```

Add the import at the top of the same file:

```python
from domains.organizations.models import Membership
```

- [ ] **Step 4: Extend `MeView`**

Replace `MeView` in `backend/api/v1/auth/views.py`:

```python
class MeView(APIView):
    """The current session: the user, their organizations, and what they may do.

    Safe method only, so no CSRF token is required.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        slug = request.query_params.get("organization")
        membership = _active_membership(request.user, slug)

        if membership is None:
            return Response(user_payload(request.user))

        permissions = resolve_permissions(
            user=request.user, organization=membership.organization
        )
        return Response(
            user_payload(
                request.user,
                organization=membership.organization,
                permissions=permissions,
            )
        )


def _active_membership(user: Any, slug: str | None) -> Any:
    """The membership this session is scoped to, or None.

    An explicitly requested organization the user does not belong to is a 404
    rather than a 403, matching HasOrgPermission: a 403 would confirm the
    organization exists.
    """
    memberships = Membership.objects.filter(
        user=user, status=Membership.Status.ACTIVE
    ).select_related("organization")

    if slug is None:
        return memberships.order_by("organization__name").first()

    membership = memberships.filter(organization__slug=slug).first()
    if membership is None:
        raise NotFound("No such organization.")
    return membership
```

Add the imports at the top of the same file:

```python
from rest_framework.exceptions import NotFound

from domains.access.services import resolve_permissions
from domains.organizations.models import Membership
```

- [ ] **Step 5: Run the tests to verify they pass**

```bash
docker compose run --rm backend pytest api/v1/auth/tests/test_me_context.py -v
```

Expected: 6 passed.

- [ ] **Step 6: Confirm the delivery layer did not leak into a domain**

```bash
docker compose run --rm backend pytest tests/test_architecture.py -v
```

Expected: 2 passed. The org lookup lives in `api/`, not in `domains/accounts` —
identity still knows nothing about tenancy.

- [ ] **Step 7: Run the full gate**

```bash
bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 8: Commit**

```bash
git add backend/api/v1/auth
git commit -m "feat: return organization context and permissions from /auth/me/"
```

---

## Part C — Frontend and close-out

### Task 16: API client with CSRF and refresh coalescing

**Files:**
- Create: `frontend/src/api/client.ts`
- Create: `frontend/src/api/client.test.ts`

**Interfaces:**
- Consumes: the backend endpoints from Task 8 — `POST /api/v1/auth/refresh/` in
  particular — and the error envelope
  `{"error": {"code": ..., "message": ..., "details": ...}}` established in
  Task 6. Auth is carried by the httpOnly `access` and `refresh` cookies; this
  module never reads them and never sends an `Authorization` header.
- Produces:
  - `apiRequest<T>(path: string, options?: RequestOptions): Promise<T>`
  - `api.get<T>(path)`, `api.post<T>(path, body?)`, `api.patch<T>(path, body)`,
    `api.del<T>(path)`
  - `class ApiError extends Error` with `status: number`, `code: string`,
    `details: unknown`
  - `onAuthLost(listener: () => void): () => void` — fires once when a refresh
    fails, so `AuthProvider` (Task 17) can clear its state
  - `resetAuthState(): void` — clears the "session ended" latch, called by
    `login` in Task 17 and by tests

The single non-obvious requirement here is **refresh coalescing**. Task 7 enables
`ROTATE_REFRESH_TOKENS` and `BLACKLIST_AFTER_ROTATION`. If three requests 401 at
the same time and each fires its own refresh, the first rotation blacklists the
token the other two are presenting, so two of the three refreshes fail and the
user is logged out by their own client. One shared in-flight promise is not an
optimisation; it is the thing that makes rotation survivable.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/api/client.test.ts`:

```ts
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { ApiError, api, apiRequest, resetAuthState } from './client'

function jsonResponse(status: number, body: unknown): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response
}

function clearCookies(): void {
  for (const entry of document.cookie.split('; ')) {
    const name = entry.split('=')[0]
    if (name) document.cookie = `${name}=; expires=Thu, 01 Jan 1970 00:00:00 GMT; path=/`
  }
}

beforeEach(() => {
  resetAuthState()
  clearCookies()
})

afterEach(() => {
  vi.unstubAllGlobals()
})

describe('apiRequest', () => {
  it('attaches X-CSRFToken from the readable cookie on an unsafe method', async () => {
    document.cookie = 'csrftoken=csrf-abc'
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }))
    vi.stubGlobal('fetch', fetchMock)

    await api.post('/api/v1/auth/login/', { email: 'a@example.com', password: 'pw-12345' })

    const init = fetchMock.mock.calls[0][1] as RequestInit
    const headers = init.headers as Record<string, string>
    expect(headers['X-CSRFToken']).toBe('csrf-abc')
    expect(init.credentials).toBe('include')
  })

  it('does not attach X-CSRFToken on a safe method', async () => {
    document.cookie = 'csrftoken=csrf-abc'
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(200, { ok: true }))
    vi.stubGlobal('fetch', fetchMock)

    await api.get('/api/v1/auth/me/')

    const init = fetchMock.mock.calls[0][1] as RequestInit
    const headers = init.headers as Record<string, string>
    expect(headers['X-CSRFToken']).toBeUndefined()
    expect(init.credentials).toBe('include')
  })

  it('refreshes once and replays the original request after a 401', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(401, { error: { code: 'not_authenticated', message: 'no' } }))
      .mockResolvedValueOnce(jsonResponse(200, {}))
      .mockResolvedValueOnce(jsonResponse(200, { email: 'a@example.com' }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(api.get('/api/v1/auth/me/')).resolves.toEqual({ email: 'a@example.com' })

    expect(fetchMock).toHaveBeenCalledTimes(3)
    expect(fetchMock.mock.calls[1][0]).toContain('/api/v1/auth/refresh/')
    expect(fetchMock.mock.calls[2][0]).toContain('/api/v1/auth/me/')
  })

  it('shares one refresh across concurrent 401s instead of stampeding', async () => {
    // Rotation blacklists the presented token, so a second parallel refresh
    // would fail against a token the first refresh already invalidated.
    const fetchMock = vi.fn((input: string) => {
      if (input.includes('/api/v1/auth/refresh/')) {
        return Promise.resolve(jsonResponse(200, {}))
      }
      const call = fetchMock.mock.calls.filter(([url]) => !String(url).includes('refresh')).length
      // The first three product calls 401; the replays succeed.
      return Promise.resolve(call <= 3 ? jsonResponse(401, { error: { code: 'x', message: 'x' } }) : jsonResponse(200, { n: call }))
    })
    vi.stubGlobal('fetch', fetchMock)

    await Promise.all([
      api.get('/api/v1/orgs/'),
      api.get('/api/v1/orgs/'),
      api.get('/api/v1/orgs/'),
    ])

    const refreshCalls = fetchMock.mock.calls.filter(([url]) => String(url).includes('/api/v1/auth/refresh/'))
    expect(refreshCalls).toHaveLength(1)
  })

  it('does not loop when the refresh itself fails', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(401, { error: { code: 'not_authenticated', message: 'no' } }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(api.get('/api/v1/auth/me/')).rejects.toBeInstanceOf(ApiError)

    // Original request + exactly one refresh attempt. No replay, no second refresh.
    expect(fetchMock).toHaveBeenCalledTimes(2)
  })

  it('stops attempting a refresh once the session has ended', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(401, { error: { code: 'not_authenticated', message: 'no' } }))
    vi.stubGlobal('fetch', fetchMock)

    await expect(api.get('/api/v1/auth/me/')).rejects.toBeInstanceOf(ApiError)
    fetchMock.mockClear()

    await expect(api.get('/api/v1/orgs/')).rejects.toBeInstanceOf(ApiError)

    expect(fetchMock).toHaveBeenCalledTimes(1)
  })

  it('surfaces the error envelope as an ApiError', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        jsonResponse(403, { error: { code: 'permission_denied', message: 'Not allowed.', details: { permission: 'org.members.invite' } } }),
      ),
    )

    await expect(apiRequest('/api/v1/orgs/acme/members/invite/', { method: 'POST' })).rejects.toMatchObject({
      status: 403,
      code: 'permission_denied',
      message: 'Not allowed.',
    })
  })
})
```

- [ ] **Step 2: Run the test to verify it fails**

```bash
docker compose exec frontend pnpm test src/api/client.test.ts
```

Expected: `Failed to load url ./client` — `src/api/client.ts` does not exist.

- [ ] **Step 3: Write the client**

Create `frontend/src/api/client.ts`:

```ts
// Resolved by the BROWSER, so it must be a host-published URL, never a Compose
// service name. See .env.example and src/api/health.ts.
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000'

const REFRESH_PATH = '/api/v1/auth/refresh/'
const CSRF_PATH = '/api/v1/auth/csrf/'
const UNSAFE_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE'])

export interface RequestOptions {
  method?: string
  body?: unknown
  signal?: AbortSignal
}

interface ErrorEnvelope {
  error?: { code?: string; message?: string; details?: unknown }
}

/** Every non-2xx response from the API arrives as one of these. */
export class ApiError extends Error {
  readonly status: number
  readonly code: string
  readonly details: unknown

  constructor(status: number, code: string, message: string, details: unknown) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.details = details
  }
}

// --- session state ----------------------------------------------------------
//
// A refresh that fails ends the session. The latch below stops every subsequent
// request from re-attempting it, which is what would otherwise turn one expired
// session into an unbounded stream of refresh calls.
let refreshInFlight: Promise<boolean> | null = null
let sessionEnded = false

const authLostListeners = new Set<() => void>()

/** Subscribe to "the refresh failed, you are logged out". Returns an unsubscribe. */
export function onAuthLost(listener: () => void): () => void {
  authLostListeners.add(listener)
  return () => {
    authLostListeners.delete(listener)
  }
}

/**
 * Clear the session-ended latch.
 *
 * Called by AuthProvider before a login attempt (an anonymous boot request
 * legitimately 401s and sets the latch) and by tests between cases.
 */
export function resetAuthState(): void {
  sessionEnded = false
  refreshInFlight = null
}

function notifyAuthLost(): void {
  for (const listener of authLostListeners) listener()
}

// --- request plumbing -------------------------------------------------------

function readCookie(name: string): string | null {
  const prefix = `${name}=`
  const entry = document.cookie.split('; ').find((candidate) => candidate.startsWith(prefix))
  return entry === undefined ? null : decodeURIComponent(entry.slice(prefix.length))
}

/**
 * Ensure the readable csrftoken cookie exists before an unsafe request.
 *
 * Django only sets that cookie when a view actually requests the token, so on a
 * cold browser it is absent and the very first POST — login or register — would
 * be sent with no X-CSRFToken and rejected 403. Task 8's GET /api/v1/auth/csrf/
 * exists solely to mint it. Safe methods skip this; the cookie is already there
 * for every request after the first.
 */
async function ensureCsrfCookie(): Promise<string | null> {
  const existing = readCookie('csrftoken')
  if (existing !== null) return existing

  await fetch(`${API_BASE_URL}${CSRF_PATH}`, { method: 'GET', credentials: 'include' })
  return readCookie('csrftoken')
}

async function send(path: string, options: RequestOptions): Promise<Response> {
  const method = (options.method ?? 'GET').toUpperCase()
  const headers: Record<string, string> = { Accept: 'application/json' }

  if (options.body !== undefined) headers['Content-Type'] = 'application/json'

  // The session cookies are httpOnly, so JS cannot attach an Authorization
  // header — which is exactly why CSRF protection is mandatory. Django's
  // csrftoken cookie is deliberately readable; this is the double-submit half.
  if (UNSAFE_METHODS.has(method)) {
    const csrfToken = await ensureCsrfCookie()
    if (csrfToken !== null) headers['X-CSRFToken'] = csrfToken
  }

  return fetch(`${API_BASE_URL}${path}`, {
    method,
    headers,
    credentials: 'include',
    signal: options.signal,
    body: options.body === undefined ? undefined : JSON.stringify(options.body),
  })
}

/**
 * Refresh the session, sharing one in-flight attempt across all callers.
 *
 * Task 7 enables ROTATE_REFRESH_TOKENS and BLACKLIST_AFTER_ROTATION. If N
 * concurrent 401s each fired their own refresh, the first rotation would
 * blacklist the token the other N-1 are presenting and log the user out. The
 * shared promise is the correctness fix, not a performance tweak.
 */
function refreshSession(): Promise<boolean> {
  if (refreshInFlight === null) {
    const attempt = send(REFRESH_PATH, { method: 'POST' })
      .then((response) => response.ok)
      .catch(() => false)
    refreshInFlight = attempt
    // Released only once settled, so any 401 arriving mid-flight joins THIS
    // attempt rather than starting a second one.
    void attempt.finally(() => {
      refreshInFlight = null
    })
  }
  return refreshInFlight
}

async function toApiError(response: Response): Promise<ApiError> {
  let envelope: ErrorEnvelope = {}
  try {
    envelope = (await response.json()) as ErrorEnvelope
  } catch {
    envelope = {}
  }
  return new ApiError(
    response.status,
    envelope.error?.code ?? 'error',
    envelope.error?.message ?? `Request failed with status ${response.status}.`,
    envelope.error?.details,
  )
}

/**
 * Call the API with credentials, CSRF, and a single refresh-and-replay on 401.
 *
 * The replay happens at most once per request. A failed refresh ends the
 * session rather than being retried, so an expired session cannot become an
 * infinite loop.
 */
export async function apiRequest<T>(path: string, options: RequestOptions = {}): Promise<T> {
  let response = await send(path, options)

  if (response.status === 401 && path !== REFRESH_PATH && !sessionEnded) {
    const refreshed = await refreshSession()
    if (!refreshed) {
      sessionEnded = true
      notifyAuthLost()
      throw await toApiError(response)
    }
    response = await send(path, options)
  }

  if (!response.ok) throw await toApiError(response)
  if (response.status === 204) return undefined as T
  return (await response.json()) as T
}

export const api = {
  get: <T>(path: string, signal?: AbortSignal): Promise<T> => apiRequest<T>(path, { signal }),
  post: <T>(path: string, body?: unknown): Promise<T> => apiRequest<T>(path, { method: 'POST', body }),
  patch: <T>(path: string, body: unknown): Promise<T> => apiRequest<T>(path, { method: 'PATCH', body }),
  del: <T>(path: string): Promise<T> => apiRequest<T>(path, { method: 'DELETE' }),
}
```

- [ ] **Step 4: Run the tests to verify they pass**

```bash
docker compose exec frontend pnpm test src/api/client.test.ts
```

Expected: 7 passed.

- [ ] **Step 5: Typecheck and lint**

```bash
docker compose exec frontend pnpm typecheck
docker compose exec frontend pnpm lint
```

Expected: both exit 0 with no output.

- [ ] **Step 6: Commit**

```bash
git add frontend/src/api/client.ts frontend/src/api/client.test.ts
git commit -m "feat(frontend): add API client with CSRF and coalesced refresh"
```

---

### Task 17: Auth context and route protection

**Files:**
- Create: `frontend/src/auth/types.ts`
- Create: `frontend/src/auth/AuthProvider.tsx`
- Create: `frontend/src/auth/ProtectedRoute.tsx`
- Create: `frontend/src/auth/usePermission.ts`
- Create: `frontend/src/auth/AuthProvider.test.tsx`
- Modify: `frontend/package.json`
- Modify: `frontend/pnpm-workspace.yaml` (only if the release-age check below requires it)

**Interfaces:**
- Consumes: `api`, `ApiError`, `onAuthLost`, `resetAuthState` from Task 16;
  `GET /api/v1/auth/me/`, `POST /api/v1/auth/login/`,
  `POST /api/v1/auth/logout/`, `POST /api/v1/auth/register/` from Task 8.
- Produces:
  - `<AuthProvider>` — hydrates from `/api/v1/auth/me/` on mount
  - `useAuth(): AuthValue` with `status`, `user`, `memberships`,
    `activeOrganization`, `permissions`, `login`, `logout`, `register`,
    `selectOrganization`, `reload`
  - `<ProtectedRoute>` — redirects to `/login` when not authenticated
  - `usePermission(permission: string): boolean`

**Routing dependency.** `frontend/package.json` currently declares only `react`
and `react-dom` — there is **no router**. Add `react-router`, which is the
current single package (the old `react-router-dom` split was retired in v7).
Verify the version before pinning rather than copying the value below:

```bash
docker compose exec frontend npm view react-router version
```

At the time of writing that reports `8.2.0`, so the pin used here is `^8.2.0`.
If pnpm refuses the install with a `minimumReleaseAge` error, the published
version is still inside the supply-chain quarantine window — add
`react-router@<exact version>` to `frontend/pnpm-workspace.yaml`'s
`minimumReleaseAgeExclude` list with a one-line reason, per the rule in
`AGENTS.md`. Do not disable the quarantine wholesale.

This contradicts the plan's Global Constraints line "No new frontend
dependencies." Amend that line to read "One new frontend dependency:
`react-router` (Task 17). Everything else in Part C is built on React 19,
TypeScript, and the Vitest/Playwright setup Phase 1 already installed."
Hand-rolling routing for five auth screens plus three org screens is more code
and worse code than one dependency.

- [ ] **Step 1: Install react-router**

```bash
docker compose exec frontend npm view react-router version
docker compose exec frontend pnpm add react-router@^8.2.0
```

Expected: `react-router` appears under `dependencies` in
`frontend/package.json` and in `pnpm-lock.yaml`. Rebuild the image so the
dependency survives a container recreate:

```bash
docker compose up -d --build frontend
```

- [ ] **Step 2: Write the shared types**

Create `frontend/src/auth/types.ts`:

```ts
/**
 * The shapes returned by GET /api/v1/auth/me/ (Task 8).
 *
 * Field names are snake_case because they are DRF serializer output, not a
 * frontend convention. Renaming them here would put a translation layer between
 * the API contract and every screen for no benefit.
 */

export interface CurrentUser {
  id: number
  email: string
  email_verified_at: string | null
}

export interface OrganizationSummary {
  slug: string
  name: string
}

export interface RoleSummary {
  id: number
  name: string
}

export interface Membership {
  id: number
  organization: OrganizationSummary
  role: RoleSummary
  status: 'invited' | 'active'
}

export interface MeResponse {
  user: CurrentUser
  memberships: Membership[]
  /** Slug of the organization the permissions below were resolved against. */
  active_organization: string | null
  permissions: string[]
}
```

- [ ] **Step 3: Write the failing test**

Create `frontend/src/auth/AuthProvider.test.tsx`:

```tsx
import { render, screen, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AuthProvider, useAuth } from './AuthProvider'
import { usePermission } from './usePermission'
import * as client from '../api/client'
import { ApiError } from '../api/client'
import type { MeResponse } from './types'

const ME: MeResponse = {
  user: { id: 1, email: 'a@example.com', email_verified_at: '2026-01-01T12:00:00Z' },
  memberships: [
    { id: 10, organization: { slug: 'acme', name: 'Acme' }, role: { id: 5, name: 'Owner' }, status: 'active' },
    { id: 11, organization: { slug: 'globex', name: 'Globex' }, role: { id: 8, name: 'Member' }, status: 'active' },
  ],
  active_organization: 'acme',
  permissions: ['org.view', 'org.members.invite'],
}

function Probe() {
  const { status, user, activeOrganization } = useAuth()
  const mayInvite = usePermission('org.members.invite')
  const mayDelete = usePermission('org.delete')
  return (
    <div>
      <span data-testid="status">{status}</span>
      <span data-testid="email">{user?.email ?? '-'}</span>
      <span data-testid="org">{activeOrganization ?? '-'}</span>
      <span data-testid="may-invite">{String(mayInvite)}</span>
      <span data-testid="may-delete">{String(mayDelete)}</span>
    </div>
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('AuthProvider', () => {
  it('hydrates the session from /api/v1/auth/me/ on mount', async () => {
    const get = vi.spyOn(client.api, 'get').mockResolvedValue(ME)

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('authenticated')
    })
    expect(get).toHaveBeenCalledWith('/api/v1/auth/me/')
    expect(screen.getByTestId('email')).toHaveTextContent('a@example.com')
    expect(screen.getByTestId('org')).toHaveTextContent('acme')
  })

  it('lands on anonymous when the boot request is unauthenticated', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('status')).toHaveTextContent('anonymous')
    })
    expect(screen.getByTestId('email')).toHaveTextContent('-')
  })

  it('reports only the permissions the backend resolved', async () => {
    vi.spyOn(client.api, 'get').mockResolvedValue(ME)

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )

    await waitFor(() => {
      expect(screen.getByTestId('may-invite')).toHaveTextContent('true')
    })
    expect(screen.getByTestId('may-delete')).toHaveTextContent('false')
  })

  it('grants nothing while the session is still loading', () => {
    vi.spyOn(client.api, 'get').mockReturnValue(new Promise(() => {}))

    render(
      <AuthProvider>
        <Probe />
      </AuthProvider>,
    )

    expect(screen.getByTestId('status')).toHaveTextContent('loading')
    expect(screen.getByTestId('may-invite')).toHaveTextContent('false')
  })
})
```

- [ ] **Step 4: Run the test to verify it fails**

```bash
docker compose exec frontend pnpm test src/auth/AuthProvider.test.tsx
```

Expected: `Failed to load url ./AuthProvider`.

- [ ] **Step 5: Write the provider**

Create `frontend/src/auth/AuthProvider.tsx`:

```tsx
import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'

import { api, onAuthLost, resetAuthState } from '../api/client'
import type { CurrentUser, MeResponse, Membership } from './types'

export type AuthStatus = 'loading' | 'authenticated' | 'anonymous'

export interface AuthValue {
  status: AuthStatus
  user: CurrentUser | null
  memberships: Membership[]
  /** Slug of the organization `permissions` was resolved against. */
  activeOrganization: string | null
  permissions: string[]
  login: (email: string, password: string) => Promise<void>
  logout: () => Promise<void>
  register: (email: string, password: string, organizationName: string) => Promise<void>
  selectOrganization: (slug: string) => Promise<void>
  reload: () => Promise<void>
}

const ANONYMOUS = {
  user: null,
  memberships: [] as Membership[],
  activeOrganization: null,
  permissions: [] as string[],
}

const AuthContext = createContext<AuthValue | null>(null)

export function useAuth(): AuthValue {
  const value = useContext(AuthContext)
  if (value === null) throw new Error('useAuth must be used inside <AuthProvider>.')
  return value
}

/**
 * Holds the session for the whole app.
 *
 * The permission list held here is a COPY of what the backend resolved. It is
 * refreshed from /api/v1/auth/me/ whenever the active organization changes,
 * because permissions are org-scoped and a stale list would gate the UI against
 * the wrong organization.
 */
export function AuthProvider({ children }: { children: ReactNode }) {
  const [status, setStatus] = useState<AuthStatus>('loading')
  const [session, setSession] = useState(ANONYMOUS)

  const hydrate = useCallback(async (slug?: string) => {
    const path = slug === undefined ? '/api/v1/auth/me/' : `/api/v1/auth/me/?organization=${encodeURIComponent(slug)}`
    try {
      const me = await api.get<MeResponse>(path)
      setSession({
        user: me.user,
        memberships: me.memberships,
        activeOrganization: me.active_organization,
        permissions: me.permissions,
      })
      setStatus('authenticated')
    } catch {
      // Any failure to establish who you are is treated as "nobody". A
      // half-known session is worse than an anonymous one.
      setSession(ANONYMOUS)
      setStatus('anonymous')
    }
  }, [])

  useEffect(() => {
    void hydrate()
  }, [hydrate])

  useEffect(
    () =>
      onAuthLost(() => {
        setSession(ANONYMOUS)
        setStatus('anonymous')
      }),
    [],
  )

  const login = useCallback(
    async (email: string, password: string) => {
      // An anonymous boot request legitimately 401s and latches the client's
      // "session ended" flag. Clear it, or the very next call would skip its
      // refresh.
      resetAuthState()
      await api.post('/api/v1/auth/login/', { email, password })
      await hydrate()
    },
    [hydrate],
  )

  const logout = useCallback(async () => {
    try {
      await api.post('/api/v1/auth/logout/')
    } finally {
      // The server blacklists the refresh token and clears the cookies. Even if
      // that call fails, the local session is over as far as this tab is
      // concerned.
      setSession(ANONYMOUS)
      setStatus('anonymous')
    }
  }, [])

  const register = useCallback(async (email: string, password: string, organizationName: string) => {
    resetAuthState()
    await api.post('/api/v1/auth/register/', {
      email,
      password,
      organization_name: organizationName,
    })
    // Registration does not log you in — the account is inactive until the
    // email address is verified (Task 3).
  }, [])

  const selectOrganization = useCallback(
    async (slug: string) => {
      await hydrate(slug)
    },
    [hydrate],
  )

  const value = useMemo<AuthValue>(
    () => ({
      status,
      user: session.user,
      memberships: session.memberships,
      activeOrganization: session.activeOrganization,
      permissions: session.permissions,
      login,
      logout,
      register,
      selectOrganization,
      reload: hydrate,
    }),
    [status, session, login, logout, register, selectOrganization, hydrate],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
```

- [ ] **Step 6: Write the permission hook**

Create `frontend/src/auth/usePermission.ts`:

```ts
import { useAuth } from './AuthProvider'

/**
 * Whether the current user holds a permission in the active organization.
 *
 * ---------------------------------------------------------------------------
 * THIS IS A UX AFFORDANCE, NOT A SECURITY CONTROL.
 *
 * The list this reads is a copy of what the backend resolved for the active
 * organization at the last /api/v1/auth/me/ call. The backend INDEPENDENTLY
 * re-derives permissions on EVERY request through `HasOrgPermission` (Task 14)
 * and will return 403 — or 404 for an organization you do not belong to —
 * regardless of what this hook returned.
 *
 * Use it to hide buttons the user cannot use. Never use it as the reason an
 * action is safe. If you find yourself relying on this hook to keep someone
 * out of something, the check belongs in a domain service and a DRF permission
 * class instead. This is the line a generated product is most likely to cross.
 * ---------------------------------------------------------------------------
 */
export function usePermission(permission: string): boolean {
  const { permissions } = useAuth()
  return permissions.includes(permission)
}
```

- [ ] **Step 7: Write the route guard**

Create `frontend/src/auth/ProtectedRoute.tsx`:

```tsx
import type { ReactNode } from 'react'
import { Navigate, useLocation } from 'react-router'

import { useAuth } from './AuthProvider'

/**
 * Keeps unauthenticated visitors off a route.
 *
 * Like usePermission, this is UX only — it saves a user from a broken screen,
 * it does not protect data. Every route it guards calls an API that enforces
 * authentication itself.
 */
export function ProtectedRoute({ children }: { children: ReactNode }) {
  const { status } = useAuth()
  const location = useLocation()

  if (status === 'loading') {
    return <p role="status">Checking your session…</p>
  }

  if (status === 'anonymous') {
    // `state` lets the login screen send the user back where they were going.
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }

  return <>{children}</>
}
```

- [ ] **Step 8: Run the tests to verify they pass**

```bash
docker compose exec frontend pnpm test src/auth/AuthProvider.test.tsx
```

Expected: 4 passed.

- [ ] **Step 9: Typecheck and lint**

```bash
docker compose exec frontend pnpm typecheck
docker compose exec frontend pnpm lint
```

Expected: both exit 0 with no output.

- [ ] **Step 10: Commit**

```bash
git add frontend/package.json frontend/pnpm-lock.yaml frontend/pnpm-workspace.yaml frontend/src/auth
git commit -m "feat(frontend): add auth context, route guard, and permission hook"
```

---

### Task 18: Auth screens

**Files:**
- Create: `frontend/src/pages/auth/LoginPage.tsx`, `RegisterPage.tsx`,
  `VerifyEmailPage.tsx`, `ForgotPasswordPage.tsx`, `ResetPasswordPage.tsx`
- Create: `frontend/src/pages/auth/LoginPage.test.tsx`
- Create: `frontend/src/pages/HomePage.tsx`
- Modify: `frontend/src/App.tsx`
- Modify: `frontend/src/App.test.tsx`

**Interfaces:**
- Consumes: `useAuth` from Task 17; `api` and `ApiError` from Task 16;
  `POST /api/v1/auth/verify-email/`, `POST /api/v1/auth/resend-verification/`,
  `POST /api/v1/auth/forgot-password/`, `POST /api/v1/auth/reset-password/`
  from Task 8.
- Produces: the five screens above, mounted at `/login`, `/register`, `/verify`,
  `/forgot-password`, `/reset-password`, plus a protected `/` home page.

These are **placeholders a product replaces**, not a design system. No CSS
framework, no component library, no styling beyond the browser default. What
they must get right is accessibility and state, because those are the parts a
product will keep: every input has a `<label htmlFor>`, every error is
associated with its field via `aria-describedby`, form-level errors live in an
`role="alert"` region, and the submit button is disabled while a request is in
flight.

- [ ] **Step 1: Write the failing test**

Create `frontend/src/pages/auth/LoginPage.test.tsx`:

```tsx
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { LoginPage } from './LoginPage'
import { AuthProvider } from '../../auth/AuthProvider'
import * as client from '../../api/client'
import { ApiError } from '../../api/client'

function renderLogin() {
  return render(
    <MemoryRouter>
      <AuthProvider>
        <LoginPage />
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('LoginPage', () => {
  it('labels its inputs so they are reachable by name', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))

    renderLogin()

    expect(screen.getByLabelText('Email')).toBeInTheDocument()
    expect(screen.getByLabelText('Password')).toBeInTheDocument()
  })

  it('disables the submit button while the request is pending', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    let release: () => void = () => {}
    vi.spyOn(client.api, 'post').mockReturnValue(
      new Promise<unknown>((resolve) => {
        release = () => resolve({})
      }),
    )

    renderLogin()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'a@example.com')
    await user.type(screen.getByLabelText('Password'), 'pw-12345')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Signing in…' })).toBeDisabled()
    })
    release()
  })

  it('shows the API error message in an alert region', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    vi.spyOn(client.api, 'post').mockRejectedValue(
      new ApiError(400, 'invalid_credentials', 'Invalid email or password.', undefined),
    )

    renderLogin()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'a@example.com')
    await user.type(screen.getByLabelText('Password'), 'wrong')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Invalid email or password.')
    })
    expect(screen.getByRole('button', { name: 'Sign in' })).toBeEnabled()
  })

  it('offers a way to resend verification when the account is unverified', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))
    vi.spyOn(client.api, 'post').mockRejectedValue(
      new ApiError(403, 'email_not_verified', 'Confirm your email address first.', undefined),
    )

    renderLogin()
    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Email'), 'a@example.com')
    await user.type(screen.getByLabelText('Password'), 'pw-12345')
    await user.click(screen.getByRole('button', { name: 'Sign in' }))

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Resend the verification email' })).toBeInTheDocument()
    })
  })
})
```

`@testing-library/user-event` is not yet installed. Add it:

```bash
docker compose exec frontend pnpm add -D @testing-library/user-event
docker compose up -d --build frontend
```

- [ ] **Step 2: Run the test to verify it fails**

```bash
docker compose exec frontend pnpm test src/pages/auth/LoginPage.test.tsx
```

Expected: `Failed to load url ./LoginPage`.

- [ ] **Step 3: Write the login screen**

Create `frontend/src/pages/auth/LoginPage.tsx`:

```tsx
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useNavigate } from 'react-router'

import { ApiError, api } from '../../api/client'
import { useAuth } from '../../auth/AuthProvider'

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [unverified, setUnverified] = useState(false)
  const [pending, setPending] = useState(false)
  const [resent, setResent] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setUnverified(false)
    setPending(true)
    try {
      await login(email, password)
      void navigate('/')
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setUnverified(caught.code === 'email_not_verified')
      } else {
        setError('Could not reach the server. Try again.')
      }
    } finally {
      setPending(false)
    }
  }

  async function handleResend() {
    setResent(false)
    // Always reports success: the endpoint is deliberately silent about whether
    // the address exists (Task 3), so the UI must be too.
    await api.post('/api/v1/auth/resend-verification/', { email })
    setResent(true)
  }

  return (
    <main>
      <h1>Sign in</h1>
      <form onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <p role="alert" id="login-error">
            {error}
          </p>
        )}

        <p>
          <label htmlFor="login-email">Email</label>
          <input
            id="login-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            aria-describedby={error === null ? undefined : 'login-error'}
            onChange={(event) => setEmail(event.target.value)}
          />
        </p>

        <p>
          <label htmlFor="login-password">Password</label>
          <input
            id="login-password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            value={password}
            aria-describedby={error === null ? undefined : 'login-error'}
            onChange={(event) => setPassword(event.target.value)}
          />
        </p>

        <button type="submit" disabled={pending}>
          {pending ? 'Signing in…' : 'Sign in'}
        </button>
      </form>

      {unverified && (
        <p>
          <button type="button" onClick={() => void handleResend()}>
            Resend the verification email
          </button>
          {resent && <span role="status"> If that address needs verifying, a new link is on its way.</span>}
        </p>
      )}

      <p>
        <Link to="/forgot-password">Forgot your password?</Link>
      </p>
      <p>
        <Link to="/register">Create an account</Link>
      </p>
    </main>
  )
}
```

- [ ] **Step 4: Write the register screen**

Create `frontend/src/pages/auth/RegisterPage.tsx`:

```tsx
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'

import { ApiError } from '../../api/client'
import { useAuth } from '../../auth/AuthProvider'

export function RegisterPage() {
  const { register } = useAuth()

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [organizationName, setOrganizationName] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [done, setDone] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setPending(true)
    try {
      await register(email, password, organizationName)
      setDone(true)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not reach the server. Try again.')
    } finally {
      setPending(false)
    }
  }

  if (done) {
    return (
      <main>
        <h1>Check your email</h1>
        <p role="status">
          We sent a verification link to {email}. The account stays inactive until the link is opened.
        </p>
        <p>
          <Link to="/login">Back to sign in</Link>
        </p>
      </main>
    )
  }

  return (
    <main>
      <h1>Create an account</h1>
      <form onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <p role="alert" id="register-error">
            {error}
          </p>
        )}

        <p>
          <label htmlFor="register-email">Email</label>
          <input
            id="register-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            aria-describedby={error === null ? undefined : 'register-error'}
            onChange={(event) => setEmail(event.target.value)}
          />
        </p>

        <p>
          <label htmlFor="register-password">Password</label>
          <input
            id="register-password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            aria-describedby={error === null ? undefined : 'register-error'}
            onChange={(event) => setPassword(event.target.value)}
          />
        </p>

        <p>
          <label htmlFor="register-organization">Organization name</label>
          <input
            id="register-organization"
            name="organization_name"
            type="text"
            required
            value={organizationName}
            aria-describedby="register-organization-help"
            onChange={(event) => setOrganizationName(event.target.value)}
          />
          <span id="register-organization-help">You become its Owner. You can rename it later.</span>
        </p>

        <button type="submit" disabled={pending}>
          {pending ? 'Creating…' : 'Create account'}
        </button>
      </form>

      <p>
        <Link to="/login">Already have an account?</Link>
      </p>
    </main>
  )
}
```

- [ ] **Step 5: Write the verify screen**

Create `frontend/src/pages/auth/VerifyEmailPage.tsx`:

```tsx
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router'

import { ApiError, api } from '../../api/client'

type State = 'idle' | 'verifying' | 'verified' | 'failed'

export function VerifyEmailPage() {
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token')

  const [state, setState] = useState<State>('idle')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (token === null) {
      setState('failed')
      setError('This link is missing its verification token.')
      return
    }

    let cancelled = false
    setState('verifying')
    api
      .post('/api/v1/auth/verify-email/', { token })
      .then(() => {
        if (cancelled) return
        setState('verified')
      })
      .catch((caught: unknown) => {
        if (cancelled) return
        setState('failed')
        setError(caught instanceof ApiError ? caught.message : 'Could not reach the server. Try again.')
      })
    return () => {
      cancelled = true
    }
  }, [token])

  return (
    <main>
      <h1>Verify your email</h1>
      {state === 'verifying' && <p role="status">Verifying…</p>}
      {state === 'verified' && (
        <>
          <p role="status" data-testid="verify-result">
            Your email address is confirmed. You can sign in now.
          </p>
          <p>
            <Link to="/login">Sign in</Link>
          </p>
        </>
      )}
      {state === 'failed' && (
        <>
          <p role="alert" data-testid="verify-result">
            {error}
          </p>
          <p>Verification links are single-use and expire after 24 hours.</p>
          <p>
            <Link to="/login">Back to sign in</Link>
          </p>
        </>
      )}
    </main>
  )
}
```

- [ ] **Step 6: Write the forgot-password screen**

Create `frontend/src/pages/auth/ForgotPasswordPage.tsx`:

```tsx
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link } from 'react-router'

import { api } from '../../api/client'

export function ForgotPasswordPage() {
  const [email, setEmail] = useState('')
  const [pending, setPending] = useState(false)
  const [done, setDone] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setPending(true)
    try {
      await api.post('/api/v1/auth/forgot-password/', { email })
    } finally {
      // The endpoint returns 204 for known and unknown addresses alike (Task 4),
      // so the screen must show the same thing either way. Reporting a failure
      // here would rebuild the account-enumeration oracle the backend avoids.
      setPending(false)
      setDone(true)
    }
  }

  if (done) {
    return (
      <main>
        <h1>Check your email</h1>
        <p role="status">If {email} has an account, a reset link is on its way. It expires in one hour.</p>
        <p>
          <Link to="/login">Back to sign in</Link>
        </p>
      </main>
    )
  }

  return (
    <main>
      <h1>Reset your password</h1>
      <form onSubmit={handleSubmit} noValidate>
        <p>
          <label htmlFor="forgot-email">Email</label>
          <input
            id="forgot-email"
            name="email"
            type="email"
            autoComplete="email"
            required
            value={email}
            onChange={(event) => setEmail(event.target.value)}
          />
        </p>
        <button type="submit" disabled={pending}>
          {pending ? 'Sending…' : 'Send reset link'}
        </button>
      </form>
      <p>
        <Link to="/login">Back to sign in</Link>
      </p>
    </main>
  )
}
```

- [ ] **Step 7: Write the reset-password screen**

Create `frontend/src/pages/auth/ResetPasswordPage.tsx`:

```tsx
import { useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router'

import { ApiError, api } from '../../api/client'

export function ResetPasswordPage() {
  const [searchParams] = useSearchParams()
  const token = searchParams.get('token')

  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [done, setDone] = useState(false)

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setPending(true)
    try {
      await api.post('/api/v1/auth/reset-password/', { token, password })
      setDone(true)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not reach the server. Try again.')
    } finally {
      setPending(false)
    }
  }

  if (token === null) {
    return (
      <main>
        <h1>Choose a new password</h1>
        <p role="alert">This link is missing its reset token.</p>
        <p>
          <Link to="/forgot-password">Request a new link</Link>
        </p>
      </main>
    )
  }

  if (done) {
    return (
      <main>
        <h1>Password changed</h1>
        <p role="status">Your password is set. Existing sessions were signed out.</p>
        <p>
          <Link to="/login">Sign in</Link>
        </p>
      </main>
    )
  }

  return (
    <main>
      <h1>Choose a new password</h1>
      <form onSubmit={handleSubmit} noValidate>
        {error !== null && (
          <p role="alert" id="reset-error">
            {error}
          </p>
        )}
        <p>
          <label htmlFor="reset-password">New password</label>
          <input
            id="reset-password"
            name="password"
            type="password"
            autoComplete="new-password"
            required
            value={password}
            aria-describedby={error === null ? undefined : 'reset-error'}
            onChange={(event) => setPassword(event.target.value)}
          />
        </p>
        <button type="submit" disabled={pending}>
          {pending ? 'Saving…' : 'Set password'}
        </button>
      </form>
    </main>
  )
}
```

- [ ] **Step 8: Move the health panel into a home page**

Create `frontend/src/pages/HomePage.tsx` with the body Phase 1 kept in
`App.tsx`, plus the identity of the signed-in user:

```tsx
import { useEffect, useState } from 'react'
import { Link } from 'react-router'

import { fetchHealth, type HealthReport } from '../api/health'
import { useAuth } from '../auth/AuthProvider'

type Status = 'loading' | 'loaded' | 'error'

export function HomePage() {
  const { user, logout } = useAuth()
  const [report, setReport] = useState<HealthReport | null>(null)
  const [status, setStatus] = useState<Status>('loading')

  useEffect(() => {
    let cancelled = false
    fetchHealth()
      .then((result) => {
        if (cancelled) return
        setReport(result)
        setStatus('loaded')
      })
      .catch(() => {
        if (cancelled) return
        setStatus('error')
      })
    return () => {
      cancelled = true
    }
  }, [])

  const overall =
    status === 'error' ? 'Unreachable' : report?.healthy ? 'Healthy' : status === 'loading' ? 'Checking…' : 'Degraded'

  return (
    <main>
      <h1>System status</h1>
      <p data-testid="signed-in-as">Signed in as {user?.email ?? 'nobody'}</p>
      <p>
        <Link to="/orgs">Organizations</Link>
      </p>
      <p data-testid="overall-status">{overall}</p>
      {report && (
        <ul>
          {(Object.keys(report.components) as Array<keyof HealthReport['components']>).map((name) => (
            <li key={name} data-testid={`component-${name}`}>
              {name}: {report.components[name] ? 'up' : 'down'}
            </li>
          ))}
        </ul>
      )}
      <button type="button" onClick={() => void logout()}>
        Sign out
      </button>
    </main>
  )
}
```

- [ ] **Step 9: Wire the routes**

Replace `frontend/src/App.tsx` entirely:

```tsx
import { BrowserRouter, Route, Routes } from 'react-router'

import { AuthProvider } from './auth/AuthProvider'
import { ProtectedRoute } from './auth/ProtectedRoute'
import { HomePage } from './pages/HomePage'
import { ForgotPasswordPage } from './pages/auth/ForgotPasswordPage'
import { LoginPage } from './pages/auth/LoginPage'
import { RegisterPage } from './pages/auth/RegisterPage'
import { ResetPasswordPage } from './pages/auth/ResetPasswordPage'
import { VerifyEmailPage } from './pages/auth/VerifyEmailPage'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/register" element={<RegisterPage />} />
          <Route path="/verify" element={<VerifyEmailPage />} />
          <Route path="/forgot-password" element={<ForgotPasswordPage />} />
          <Route path="/reset-password" element={<ResetPasswordPage />} />
          <Route
            path="/"
            element={
              <ProtectedRoute>
                <HomePage />
              </ProtectedRoute>
            }
          />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
```

- [ ] **Step 10: Update the Phase 1 App test**

`App.test.tsx` rendered `<App />` and asserted on health output. `/` is now
protected, so the test must supply an authenticated session. Replace
`frontend/src/App.test.tsx` entirely:

```tsx
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { AuthProvider } from './auth/AuthProvider'
import { ProtectedRoute } from './auth/ProtectedRoute'
import { HomePage } from './pages/HomePage'
import * as client from './api/client'
import { ApiError } from './api/client'
import * as healthApi from './api/health'
import type { MeResponse } from './auth/types'

const ME: MeResponse = {
  user: { id: 1, email: 'a@example.com', email_verified_at: '2026-01-01T12:00:00Z' },
  memberships: [],
  active_organization: null,
  permissions: [],
}

function renderHome() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <AuthProvider>
        <ProtectedRoute>
          <HomePage />
        </ProtectedRoute>
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('HomePage', () => {
  it('renders each component status once the report loads', async () => {
    vi.spyOn(client.api, 'get').mockResolvedValue(ME)
    vi.spyOn(healthApi, 'fetchHealth').mockResolvedValue({
      healthy: true,
      components: { database: true, redis: true, celery: true },
    })

    renderHome()

    await waitFor(() => {
      expect(screen.getByTestId('component-database')).toHaveTextContent('up')
    })
    expect(screen.getByTestId('component-redis')).toHaveTextContent('up')
    expect(screen.getByTestId('component-celery')).toHaveTextContent('up')
    expect(screen.getByTestId('overall-status')).toHaveTextContent('Healthy')
    expect(screen.getByTestId('signed-in-as')).toHaveTextContent('a@example.com')
  })

  it('shows which component is down when the system is degraded', async () => {
    vi.spyOn(client.api, 'get').mockResolvedValue(ME)
    vi.spyOn(healthApi, 'fetchHealth').mockResolvedValue({
      healthy: false,
      components: { database: true, redis: false, celery: true },
    })

    renderHome()

    await waitFor(() => {
      expect(screen.getByTestId('component-redis')).toHaveTextContent('down')
    })
    expect(screen.getByTestId('overall-status')).toHaveTextContent('Degraded')
  })

  it('shows an error state when the backend is unreachable', async () => {
    vi.spyOn(client.api, 'get').mockResolvedValue(ME)
    vi.spyOn(healthApi, 'fetchHealth').mockRejectedValue(new Error('network down'))

    renderHome()

    await waitFor(() => {
      expect(screen.getByTestId('overall-status')).toHaveTextContent('Unreachable')
    })
  })

  it('does not render the protected page for an anonymous visitor', async () => {
    vi.spyOn(client.api, 'get').mockRejectedValue(new ApiError(401, 'not_authenticated', 'no', undefined))

    renderHome()

    await waitFor(() => {
      expect(screen.queryByTestId('overall-status')).not.toBeInTheDocument()
    })
  })
})
```

- [ ] **Step 11: Run the tests to verify they pass**

```bash
docker compose exec frontend pnpm test
```

Expected: 19 passed across `src/api/client.test.ts` (7),
`src/api/health.test.ts` (4), `src/auth/AuthProvider.test.tsx` (4),
`src/pages/auth/LoginPage.test.tsx` (4), and `src/App.test.tsx` (4) — 23 total.

- [ ] **Step 12: Serve deep links from the dev server**

Vite's dev server 404s on a hard refresh of `/login` unless it falls back to
`index.html`. Add the fallback to `frontend/vite.config.ts` by replacing the
`server` block:

```ts
  server: {
    host: '0.0.0.0',
    port: 5173,
    // Docker bind mounts on Windows do not deliver inotify events reliably.
    // Polling costs CPU but is the difference between HMR working and not.
    watch: { usePolling: true, interval: 300 },
  },
  appType: 'spa',
```

`appType: 'spa'` is Vite's default, but stating it here is the documented switch
a product flips if it ever adds a custom server — and it makes the client-side
routing requirement explicit rather than accidental.

- [ ] **Step 13: Typecheck, lint, and verify deep links**

```bash
docker compose exec frontend pnpm typecheck
docker compose exec frontend pnpm lint
curl -s -o /dev/null -w "login:%{http_code}\n" http://localhost:5173/login
```

Expected: both checks exit 0; `login:200`.

- [ ] **Step 14: Commit**

```bash
git add frontend/package.json frontend/pnpm-lock.yaml frontend/src frontend/vite.config.ts
git commit -m "feat(frontend): add auth screens and application routing"
```

---

### Task 19: Organization management screens

**Files:**
- Create: `frontend/src/api/orgs.ts`
- Create: `frontend/src/pages/orgs/OrganizationSwitcher.tsx`,
  `MemberListPage.tsx`, `RoleEditorPage.tsx`
- Create: `frontend/src/pages/orgs/MemberListPage.test.tsx`,
  `RoleEditorPage.test.tsx`
- Modify: `frontend/src/App.tsx`

**Interfaces:**
- Consumes: `api` and `ApiError` from Task 16; `useAuth` and `usePermission`
  from Task 17; the Task 14 endpoints
  `GET /api/v1/orgs/<slug>/members/`,
  `POST /api/v1/orgs/<slug>/members/invite/`,
  `DELETE /api/v1/orgs/<slug>/members/<id>/`,
  `PATCH /api/v1/orgs/<slug>/members/<id>/role/`,
  `GET|POST /api/v1/orgs/<slug>/roles/`,
  `PATCH|DELETE /api/v1/orgs/<slug>/roles/<id>/`, and
  `GET /api/v1/orgs/permissions/`.
- Produces: `frontend/src/api/orgs.ts` with `listMembers`, `inviteMember`,
  `removeMember`, `assignRole`, `listRoles`, `createRole`, `setRolePermissions`,
  `fetchPermissionCatalogue`; the three screens mounted at `/orgs`,
  `/orgs/:slug/members`, `/orgs/:slug/roles`.

**Assumed response shapes from Task 14**, stated here so the mismatch is
obvious if Task 14 chose differently: member and role lists use the DRF
pagination envelope `{count, next, previous, results}` introduced in Task 6;
the permission catalogue is a **flat array**, not paginated, because it is a
fixed code-declared vocabulary rather than a queryset. If Task 14 paginated the
catalogue, change `fetchPermissionCatalogue` to unwrap `results` and note it in
the close-out.

- [ ] **Step 1: Write the failing tests**

Create `frontend/src/pages/orgs/MemberListPage.test.tsx`:

```tsx
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { MemberListPage } from './MemberListPage'
import { AuthProvider } from '../../auth/AuthProvider'
import * as client from '../../api/client'
import type { MeResponse } from '../../auth/types'

function me(permissions: string[]): MeResponse {
  return {
    user: { id: 1, email: 'owner@example.com', email_verified_at: '2026-01-01T12:00:00Z' },
    memberships: [
      { id: 10, organization: { slug: 'acme', name: 'Acme' }, role: { id: 5, name: 'Owner' }, status: 'active' },
    ],
    active_organization: 'acme',
    permissions,
  }
}

const MEMBERS = {
  count: 2,
  next: null,
  previous: null,
  results: [
    { id: 10, email: 'owner@example.com', role: { id: 5, name: 'Owner' }, status: 'active' },
    { id: 11, email: 'friend@example.com', role: { id: 7, name: 'Member' }, status: 'invited' },
  ],
}

const ROLES = {
  count: 2,
  next: null,
  previous: null,
  results: [
    { id: 5, name: 'Owner', is_system: true, description: '', permissions: ['org.view'] },
    { id: 7, name: 'Member', is_system: true, description: '', permissions: ['org.view'] },
  ],
}

function renderMembers(permissions: string[]) {
  vi.spyOn(client.api, 'get').mockImplementation((path: string) => {
    if (path === '/api/v1/auth/me/') return Promise.resolve(me(permissions))
    if (path.includes('/members/')) return Promise.resolve(MEMBERS)
    if (path.includes('/roles/')) return Promise.resolve(ROLES)
    return Promise.reject(new Error(`unexpected GET ${path}`))
  })
  return render(
    <MemoryRouter initialEntries={['/orgs/acme/members']}>
      <AuthProvider>
        <Routes>
          <Route path="/orgs/:slug/members" element={<MemberListPage />} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('MemberListPage', () => {
  it('lists the organization members with their role and status', async () => {
    renderMembers(['org.members.view'])

    await waitFor(() => {
      expect(screen.getByTestId('member-11')).toHaveTextContent('friend@example.com')
    })
    expect(screen.getByTestId('member-11')).toHaveTextContent('invited')
    expect(screen.getByTestId('member-10')).toHaveTextContent('Owner')
  })

  it('hides the invite form without org.members.invite', async () => {
    renderMembers(['org.members.view'])

    await waitFor(() => {
      expect(screen.getByTestId('member-10')).toBeInTheDocument()
    })
    expect(screen.queryByLabelText('Invite by email')).not.toBeInTheDocument()
  })

  it('posts an invitation when the permission is held', async () => {
    renderMembers(['org.members.view', 'org.members.invite'])
    const post = vi.spyOn(client.api, 'post').mockResolvedValue({})

    await waitFor(() => {
      expect(screen.getByLabelText('Invite by email')).toBeInTheDocument()
    })

    const user = userEvent.setup()
    await user.type(screen.getByLabelText('Invite by email'), 'new@example.com')
    await user.click(screen.getByRole('button', { name: 'Send invitation' }))

    await waitFor(() => {
      expect(post).toHaveBeenCalledWith('/api/v1/orgs/acme/members/invite/', {
        email: 'new@example.com',
        role_id: 5,
      })
    })
  })
})
```

Create `frontend/src/pages/orgs/RoleEditorPage.test.tsx`:

```tsx
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter, Route, Routes } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { RoleEditorPage } from './RoleEditorPage'
import { AuthProvider } from '../../auth/AuthProvider'
import * as client from '../../api/client'
import type { MeResponse } from '../../auth/types'

const ME: MeResponse = {
  user: { id: 1, email: 'owner@example.com', email_verified_at: '2026-01-01T12:00:00Z' },
  memberships: [
    { id: 10, organization: { slug: 'acme', name: 'Acme' }, role: { id: 5, name: 'Owner' }, status: 'active' },
  ],
  active_organization: 'acme',
  permissions: ['org.roles.view', 'org.roles.manage'],
}

const CATALOGUE = [
  { code: 'org.view', description: 'View the organization' },
  { code: 'org.members.invite', description: 'Invite members' },
  { code: 'org.roles.manage', description: 'Manage roles' },
]

const ROLES = {
  count: 2,
  next: null,
  previous: null,
  results: [
    { id: 5, name: 'Owner', is_system: true, description: '', permissions: CATALOGUE.map((p) => p.code) },
    { id: 9, name: 'Support', is_system: false, description: '', permissions: ['org.view'] },
  ],
}

function renderRoles() {
  vi.spyOn(client.api, 'get').mockImplementation((path: string) => {
    if (path === '/api/v1/auth/me/') return Promise.resolve(ME)
    if (path === '/api/v1/orgs/permissions/') return Promise.resolve({ permissions: CATALOGUE })
    if (path.includes('/roles/')) return Promise.resolve(ROLES)
    return Promise.reject(new Error(`unexpected GET ${path}`))
  })
  return render(
    <MemoryRouter initialEntries={['/orgs/acme/roles']}>
      <AuthProvider>
        <Routes>
          <Route path="/orgs/:slug/roles" element={<RoleEditorPage />} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('RoleEditorPage', () => {
  it('renders the permission catalogue as checkboxes for the selected role', async () => {
    renderRoles()

    await waitFor(() => {
      expect(screen.getByLabelText('org.view — View the organization')).toBeChecked()
    })
    expect(screen.getByLabelText('org.members.invite — Invite members')).not.toBeChecked()
  })

  it('refuses to edit a system role', async () => {
    renderRoles()
    const user = userEvent.setup()

    await waitFor(() => {
      expect(screen.getByLabelText('Role')).toBeInTheDocument()
    })
    await user.selectOptions(screen.getByLabelText('Role'), '5')

    expect(screen.getByLabelText('org.view — View the organization')).toBeDisabled()
    expect(screen.getByRole('button', { name: 'Save permissions' })).toBeDisabled()
  })

  it('patches the selected permissions for a custom role', async () => {
    renderRoles()
    const patch = vi.spyOn(client.api, 'patch').mockResolvedValue({})
    const user = userEvent.setup()

    await waitFor(() => {
      expect(screen.getByLabelText('org.members.invite — Invite members')).toBeInTheDocument()
    })
    await user.click(screen.getByLabelText('org.members.invite — Invite members'))
    await user.click(screen.getByRole('button', { name: 'Save permissions' }))

    await waitFor(() => {
      expect(patch).toHaveBeenCalledWith('/api/v1/orgs/acme/roles/9/', {
        permissions: ['org.view', 'org.members.invite'],
      })
    })
  })
})
```

- [ ] **Step 2: Run the tests to verify they fail**

```bash
docker compose exec frontend pnpm test src/pages/orgs
```

Expected: `Failed to load url ./MemberListPage` and `./RoleEditorPage`.

- [ ] **Step 3: Write the org API module**

Create `frontend/src/api/orgs.ts`:

```ts
import { api } from './client'

export interface Paginated<T> {
  count: number
  next: string | null
  previous: string | null
  results: T[]
}

export interface MemberRow {
  id: number
  email: string
  role: { id: number; name: string }
  status: 'invited' | 'active'
}

export interface RoleRow {
  id: number
  name: string
  is_system: boolean
  description: string
  permissions: string[]
}

export interface PermissionDescriptor {
  code: string
  description: string
}

export const listMembers = (slug: string): Promise<Paginated<MemberRow>> =>
  api.get<Paginated<MemberRow>>(`/api/v1/orgs/${slug}/members/`)

export const inviteMember = (slug: string, email: string, roleId: number): Promise<unknown> =>
  api.post(`/api/v1/orgs/${slug}/members/invite/`, { email, role_id: roleId })

export const removeMember = (slug: string, membershipId: number): Promise<unknown> =>
  api.del(`/api/v1/orgs/${slug}/members/${membershipId}/`)

export const assignRole = (slug: string, membershipId: number, roleId: number): Promise<unknown> =>
  api.patch(`/api/v1/orgs/${slug}/members/${membershipId}/role/`, { role_id: roleId })

export const listRoles = (slug: string): Promise<Paginated<RoleRow>> =>
  api.get<Paginated<RoleRow>>(`/api/v1/orgs/${slug}/roles/`)

export const createRole = (slug: string, name: string): Promise<RoleRow> =>
  api.post<RoleRow>(`/api/v1/orgs/${slug}/roles/`, { name })

export const setRolePermissions = (slug: string, roleId: number, permissions: string[]): Promise<unknown> =>
  api.patch(`/api/v1/orgs/${slug}/roles/${roleId}/`, { permissions })

/**
 * The permission catalogue is a fixed, code-declared vocabulary rather than a
 * queryset, so it is not paginated. Task 14 wraps it in a `permissions` key
 * rather than returning a bare array, which leaves room to add catalogue
 * metadata later without breaking this caller.
 */
export const fetchPermissionCatalogue = async (): Promise<PermissionDescriptor[]> => {
  const body = await api.get<{ permissions: PermissionDescriptor[] }>(
    '/api/v1/orgs/permissions/',
  )
  return body.permissions
}
```

- [ ] **Step 4: Write the organization switcher**

Create `frontend/src/pages/orgs/OrganizationSwitcher.tsx`:

```tsx
import { Link } from 'react-router'

import { useAuth } from '../../auth/AuthProvider'

/**
 * Chooses which organization the rest of the app is scoped to.
 *
 * Switching re-hydrates from /api/v1/auth/me/ rather than filtering a cached
 * list, because permissions are org-scoped: the backend must be the one that
 * says what this user may do HERE.
 */
export function OrganizationSwitcher() {
  const { memberships, activeOrganization, selectOrganization } = useAuth()

  return (
    <main>
      <h1>Organizations</h1>

      {memberships.length === 0 && <p role="status">You are not a member of any organization yet.</p>}

      <p>
        <label htmlFor="org-switcher">Active organization</label>
        <select
          id="org-switcher"
          value={activeOrganization ?? ''}
          onChange={(event) => void selectOrganization(event.target.value)}
        >
          {activeOrganization === null && <option value="">Choose one…</option>}
          {memberships.map((membership) => (
            <option key={membership.organization.slug} value={membership.organization.slug}>
              {membership.organization.name}
            </option>
          ))}
        </select>
      </p>

      <ul>
        {memberships.map((membership) => (
          <li key={membership.organization.slug} data-testid={`membership-${membership.organization.slug}`}>
            {membership.organization.name} — {membership.role.name} ({membership.status})
            {' · '}
            <Link to={`/orgs/${membership.organization.slug}/members`}>Members</Link>
            {' · '}
            <Link to={`/orgs/${membership.organization.slug}/roles`}>Roles</Link>
          </li>
        ))}
      </ul>
    </main>
  )
}
```

- [ ] **Step 5: Write the member list**

Create `frontend/src/pages/orgs/MemberListPage.tsx`:

```tsx
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useParams } from 'react-router'

import { ApiError } from '../../api/client'
import { assignRole, inviteMember, listMembers, listRoles, removeMember } from '../../api/orgs'
import type { MemberRow, RoleRow } from '../../api/orgs'
import { usePermission } from '../../auth/usePermission'

export function MemberListPage() {
  const { slug = '' } = useParams<{ slug: string }>()

  const mayInvite = usePermission('org.members.invite')
  const mayRemove = usePermission('org.members.remove')
  const mayManageRoles = usePermission('org.roles.manage')

  const [members, setMembers] = useState<MemberRow[]>([])
  const [roles, setRoles] = useState<RoleRow[]>([])
  const [inviteEmail, setInviteEmail] = useState('')
  const [inviteRoleId, setInviteRoleId] = useState<number | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)

  const load = useCallback(async () => {
    try {
      const [memberPage, rolePage] = await Promise.all([listMembers(slug), listRoles(slug)])
      setMembers(memberPage.results)
      setRoles(rolePage.results)
      setInviteRoleId((current) => current ?? rolePage.results[0]?.id ?? null)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not load this organization.')
    }
  }, [slug])

  useEffect(() => {
    void load()
  }, [load])

  async function handleInvite(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (inviteRoleId === null) return
    setError(null)
    setPending(true)
    try {
      await inviteMember(slug, inviteEmail, inviteRoleId)
      setInviteEmail('')
      await load()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not send that invitation.')
    } finally {
      setPending(false)
    }
  }

  async function handleRoleChange(membershipId: number, roleId: number) {
    setError(null)
    try {
      await assignRole(slug, membershipId, roleId)
      await load()
    } catch (caught) {
      // The backend refuses to strip the last active Owner (Task 12). Surfacing
      // its message verbatim is correct: the rule lives there, not here.
      setError(caught instanceof ApiError ? caught.message : 'Could not change that role.')
    }
  }

  async function handleRemove(membershipId: number) {
    setError(null)
    try {
      await removeMember(slug, membershipId)
      await load()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not remove that member.')
    }
  }

  return (
    <main>
      <h1>Members of {slug}</h1>
      <p>
        <Link to="/orgs">All organizations</Link>
        {' · '}
        <Link to={`/orgs/${slug}/roles`}>Roles</Link>
      </p>

      {error !== null && <p role="alert">{error}</p>}

      <ul>
        {members.map((member) => (
          <li key={member.id} data-testid={`member-${member.id}`}>
            {member.email} — {member.role.name} ({member.status}){' '}
            {mayManageRoles && (
              <>
                <label htmlFor={`role-${member.id}`}>Role for {member.email}</label>
                <select
                  id={`role-${member.id}`}
                  value={member.role.id}
                  onChange={(event) => void handleRoleChange(member.id, Number(event.target.value))}
                >
                  {roles.map((role) => (
                    <option key={role.id} value={role.id}>
                      {role.name}
                    </option>
                  ))}
                </select>
              </>
            )}
            {mayRemove && (
              <button type="button" onClick={() => void handleRemove(member.id)}>
                Remove {member.email}
              </button>
            )}
          </li>
        ))}
      </ul>

      {/* Hidden without the permission — a UX affordance. HasOrgPermission
          rejects the request regardless of whether this form was rendered. */}
      {mayInvite && (
        <form onSubmit={handleInvite} noValidate>
          <h2>Invite a member</h2>
          <p>
            <label htmlFor="invite-email">Invite by email</label>
            <input
              id="invite-email"
              name="email"
              type="email"
              required
              value={inviteEmail}
              onChange={(event) => setInviteEmail(event.target.value)}
            />
          </p>
          <p>
            <label htmlFor="invite-role">Invite as role</label>
            <select
              id="invite-role"
              value={inviteRoleId ?? ''}
              onChange={(event) => setInviteRoleId(Number(event.target.value))}
            >
              {roles.map((role) => (
                <option key={role.id} value={role.id}>
                  {role.name}
                </option>
              ))}
            </select>
          </p>
          <button type="submit" disabled={pending || inviteRoleId === null}>
            {pending ? 'Sending…' : 'Send invitation'}
          </button>
        </form>
      )}
    </main>
  )
}
```

- [ ] **Step 6: Write the role editor**

Create `frontend/src/pages/orgs/RoleEditorPage.tsx`:

```tsx
import { useCallback, useEffect, useState } from 'react'
import type { FormEvent } from 'react'
import { Link, useParams } from 'react-router'

import { ApiError } from '../../api/client'
import { createRole, fetchPermissionCatalogue, listRoles, setRolePermissions } from '../../api/orgs'
import type { PermissionDescriptor, RoleRow } from '../../api/orgs'
import { usePermission } from '../../auth/usePermission'

export function RoleEditorPage() {
  const { slug = '' } = useParams<{ slug: string }>()
  const mayManage = usePermission('org.roles.manage')

  const [roles, setRoles] = useState<RoleRow[]>([])
  const [catalogue, setCatalogue] = useState<PermissionDescriptor[]>([])
  const [selectedRoleId, setSelectedRoleId] = useState<number | null>(null)
  const [selected, setSelected] = useState<string[]>([])
  const [newRoleName, setNewRoleName] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [pending, setPending] = useState(false)
  const [saved, setSaved] = useState(false)

  const load = useCallback(async () => {
    try {
      const [rolePage, permissions] = await Promise.all([listRoles(slug), fetchPermissionCatalogue()])
      setRoles(rolePage.results)
      setCatalogue(permissions)
      // Default to the first role a product can actually edit, so the screen
      // opens on something useful rather than on a locked system role.
      const editable = rolePage.results.find((role) => !role.is_system) ?? rolePage.results[0]
      if (editable !== undefined) {
        setSelectedRoleId(editable.id)
        setSelected(editable.permissions)
      }
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not load roles.')
    }
  }, [slug])

  useEffect(() => {
    void load()
  }, [load])

  const selectedRole = roles.find((role) => role.id === selectedRoleId) ?? null
  const locked = selectedRole === null || selectedRole.is_system || !mayManage

  function handleSelectRole(roleId: number) {
    const role = roles.find((candidate) => candidate.id === roleId)
    setSelectedRoleId(roleId)
    setSelected(role?.permissions ?? [])
    setSaved(false)
  }

  function toggle(code: string) {
    setSaved(false)
    setSelected((current) => (current.includes(code) ? current.filter((item) => item !== code) : [...current, code]))
  }

  async function handleSave() {
    if (selectedRoleId === null) return
    setError(null)
    setPending(true)
    try {
      // Sent in catalogue order so the request body is stable and diffable.
      const ordered = catalogue.map((permission) => permission.code).filter((code) => selected.includes(code))
      await setRolePermissions(slug, selectedRoleId, ordered)
      setSaved(true)
      await load()
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not save those permissions.')
    } finally {
      setPending(false)
    }
  }

  async function handleCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setError(null)
    setPending(true)
    try {
      const role = await createRole(slug, newRoleName)
      setNewRoleName('')
      await load()
      handleSelectRole(role.id)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not create that role.')
    } finally {
      setPending(false)
    }
  }

  return (
    <main>
      <h1>Roles in {slug}</h1>
      <p>
        <Link to="/orgs">All organizations</Link>
        {' · '}
        <Link to={`/orgs/${slug}/members`}>Members</Link>
      </p>

      {error !== null && <p role="alert">{error}</p>}
      {saved && <p role="status">Permissions saved.</p>}

      <p>
        <label htmlFor="role-select">Role</label>
        <select
          id="role-select"
          value={selectedRoleId ?? ''}
          onChange={(event) => handleSelectRole(Number(event.target.value))}
        >
          {roles.map((role) => (
            <option key={role.id} value={role.id}>
              {role.name}
              {role.is_system ? ' (system)' : ''}
            </option>
          ))}
        </select>
      </p>

      {selectedRole?.is_system === true && (
        <p role="status">System roles are fixed. Create a custom role to choose your own permissions.</p>
      )}

      <fieldset>
        <legend>Permissions</legend>
        {catalogue.map((permission) => (
          <p key={permission.code}>
            <input
              id={`permission-${permission.code}`}
              type="checkbox"
              checked={selected.includes(permission.code)}
              disabled={locked}
              onChange={() => toggle(permission.code)}
            />
            <label htmlFor={`permission-${permission.code}`}>
              {permission.code} — {permission.description}
            </label>
          </p>
        ))}
      </fieldset>

      <button type="button" disabled={locked || pending} onClick={() => void handleSave()}>
        {pending ? 'Saving…' : 'Save permissions'}
      </button>

      {mayManage && (
        <form onSubmit={handleCreate} noValidate>
          <h2>Create a role</h2>
          <p>
            <label htmlFor="new-role-name">Role name</label>
            <input
              id="new-role-name"
              name="name"
              type="text"
              required
              value={newRoleName}
              onChange={(event) => setNewRoleName(event.target.value)}
            />
          </p>
          <button type="submit" disabled={pending || newRoleName.trim() === ''}>
            Create role
          </button>
        </form>
      )}
    </main>
  )
}
```

- [ ] **Step 7: Mount the routes**

In `frontend/src/App.tsx`, add these imports below the existing page imports:

```tsx
import { MemberListPage } from './pages/orgs/MemberListPage'
import { OrganizationSwitcher } from './pages/orgs/OrganizationSwitcher'
import { RoleEditorPage } from './pages/orgs/RoleEditorPage'
```

And add these three routes inside `<Routes>`, directly after the `path="/"`
route:

```tsx
          <Route
            path="/orgs"
            element={
              <ProtectedRoute>
                <OrganizationSwitcher />
              </ProtectedRoute>
            }
          />
          <Route
            path="/orgs/:slug/members"
            element={
              <ProtectedRoute>
                <MemberListPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/orgs/:slug/roles"
            element={
              <ProtectedRoute>
                <RoleEditorPage />
              </ProtectedRoute>
            }
          />
```

- [ ] **Step 8: Run the tests to verify they pass**

```bash
docker compose exec frontend pnpm test src/pages/orgs
```

Expected: 6 passed.

- [ ] **Step 9: Run the whole frontend gate**

```bash
docker compose exec frontend pnpm test
docker compose exec frontend pnpm typecheck
docker compose exec frontend pnpm lint
```

Expected: 29 passed; typecheck and lint exit 0.

- [ ] **Step 10: Commit**

```bash
git add frontend/src
git commit -m "feat(frontend): add organization switcher, member list, and role editor"
```

---

### Task 20: Astro entry points

**Files:**
- Create: `website/src/pages/register.astro`, `website/src/pages/login.astro`
- Modify: `website/src/pages/index.astro`

**Interfaces:**
- Consumes: `PUBLIC_APP_URL`, already defined in `.env.example`, already passed
  to the `website` service in `compose.yaml`, and already read by
  `website/src/pages/index.astro`. **No new environment variable is
  introduced**, so `.env.example` needs no change in this task.
- Produces: `/register` and `/login` on the Astro site, each linking to the
  corresponding route in the React app.

`website/` contains **no authentication logic**. These pages link; they do not
post credentials, do not read cookies, and do not import anything from
`frontend/`. Registration happens in the app, where the CSRF and cookie story
lives. If a product later wants a form on the marketing site, it should still
submit into the app rather than duplicating the flow.

- [ ] **Step 1: Write the register entry point**

Create `website/src/pages/register.astro`:

```astro
---
import Base from '../layouts/Base.astro'

// Resolved at build time from the environment; see .env.example. The website
// only ever LINKS to the app — no authentication logic lives here, because the
// cookie and CSRF story belongs entirely to the app and the API.
const appUrl = import.meta.env.PUBLIC_APP_URL ?? 'http://localhost:5173'
---

<Base title="Create an account">
  <main>
    <h1>Create an account</h1>
    <p>
      Replace this page with the product's real sign-up pitch. It exists to prove the public site
      hands off to the application cleanly.
    </p>
    <a href={`${appUrl}/register`} data-testid="register-link">Create your account</a>
    <p>
      Already have one? <a href={`${appUrl}/login`} data-testid="login-link">Sign in</a>
    </p>
  </main>
</Base>
```

- [ ] **Step 2: Write the login entry point**

Create `website/src/pages/login.astro`:

```astro
---
import Base from '../layouts/Base.astro'

// See register.astro: this is a link, not a login form.
const appUrl = import.meta.env.PUBLIC_APP_URL ?? 'http://localhost:5173'
---

<Base title="Sign in">
  <main>
    <h1>Sign in</h1>
    <p>Signing in happens in the application.</p>
    <a href={`${appUrl}/login`} data-testid="login-link">Continue to sign in</a>
    <p>
      No account yet? <a href="/register" data-testid="register-link">Create one</a>
    </p>
  </main>
</Base>
```

- [ ] **Step 3: Link the entry points from the landing page**

Replace `website/src/pages/index.astro` entirely:

```astro
---
import Base from '../layouts/Base.astro'

// Resolved at build time from the environment; see .env.example.
const appUrl = import.meta.env.PUBLIC_APP_URL ?? 'http://localhost:5173'
---

<Base title="Project Template">
  <main>
    <h1>Project Template</h1>
    <p>
      Replace this page with the product's public website. This placeholder exists to prove the
      Astro service builds and serves.
    </p>
    <a href={appUrl} data-testid="app-link">Open the application</a>
    <nav>
      <a href="/register" data-testid="register-entry">Create an account</a>
      {' · '}
      <a href="/login" data-testid="login-entry">Sign in</a>
    </nav>
  </main>
</Base>
```

- [ ] **Step 4: Check and build the site**

```bash
docker compose exec website pnpm check
docker compose exec website pnpm build
```

Expected: `astro check` reports `0 errors, 0 warnings, 0 hints`; the build
completes and reports three pages (`/`, `/register`, `/login`).

- [ ] **Step 5: Verify the pages serve**

```bash
curl -s -o /dev/null -w "register:%{http_code}\n" http://localhost:4321/register
curl -s -o /dev/null -w "login:%{http_code}\n" http://localhost:4321/login
curl -s http://localhost:4321/register | grep -o 'http://localhost:5173/register'
```

Expected: `register:200`, `login:200`, and the app URL echoed once — proving
`PUBLIC_APP_URL` was actually substituted rather than defaulted silently.

- [ ] **Step 6: Commit**

```bash
git add website/src/pages
git commit -m "feat(website): add register and login entry points into the app"
```

---

### Task 21: End-to-end flow and Phase 2 close-out

**Files:**
- Create: `backend/domains/accounts/management/__init__.py`,
  `management/commands/__init__.py`,
  `management/commands/issue_verification_token.py`
- Create: `backend/domains/accounts/tests/test_management_commands.py`
- Create: `frontend/e2e/identity.spec.ts`
- Modify: `AGENTS.md`, `CLAUDE.md`, `sprint_status.md`, `sprint_history.md`

**Interfaces:**
- Consumes: everything in Tasks 1–20.
- Produces: a Playwright spec covering the spec §8 flow — register → verify →
  login → reach a protected page → invite a member → logout — and the closed-out
  Phase 2 record.

**How the test gets the verification token.** Email in development uses the
console adapter (Task 5), which writes the message to the container log. Parsing
`docker compose logs` is timing-dependent and breaks the moment log formatting
changes, so the test does **not** do that. Instead it calls a management command
that issues a fresh verification token for an address and prints the plaintext:

```bash
docker compose exec -T backend python manage.py issue_verification_token <email>
```

This is the single chosen approach. The command refuses to run when
`settings.DEBUG` is false, so it cannot be used against a production deployment
even if it ships in the image. It issues a **new** token rather than recovering
the emailed one, because tokens are stored hashed and the plaintext genuinely
cannot be recovered — that property is the point of Task 2 and must not be
weakened to make a test easier.

- [ ] **Step 1: Write the failing test for the command**

Create `backend/domains/accounts/tests/test_management_commands.py`:

```python
"""The test-only verification-token command.

It exists so the Playwright flow can verify an account without scraping logs.
Its refusal to run outside DEBUG is the part that matters — that is what keeps a
convenience for tests from becoming an account-takeover primitive in production.
"""

import io

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from domains.accounts import services, tokens
from domains.accounts.models import EmailVerificationToken, User

from .conftest import T0

pytestmark = pytest.mark.django_db


@pytest.fixture
def user() -> User:
    return User.objects.create_user(email="a@example.com", password="pw-12345")


def test_it_prints_a_usable_token(user: User, settings) -> None:
    settings.DEBUG = True
    out = io.StringIO()

    call_command("issue_verification_token", "a@example.com", stdout=out)
    raw = out.getvalue().strip()

    verified = services.verify_email(raw_token=raw, now=T0)
    assert verified == user


def test_the_printed_token_is_not_what_is_stored(user: User, settings) -> None:
    settings.DEBUG = True
    out = io.StringIO()

    call_command("issue_verification_token", "a@example.com", stdout=out)
    raw = out.getvalue().strip()

    assert EmailVerificationToken.objects.get().token_hash != raw
    assert tokens._hash(raw) == EmailVerificationToken.objects.get().token_hash


def test_it_refuses_to_run_outside_debug(user: User, settings) -> None:
    settings.DEBUG = False
    with pytest.raises(CommandError):
        call_command("issue_verification_token", "a@example.com", stdout=io.StringIO())


def test_it_reports_an_unknown_address(settings) -> None:
    settings.DEBUG = True
    with pytest.raises(CommandError):
        call_command("issue_verification_token", "nobody@example.com", stdout=io.StringIO())
```

- [ ] **Step 2: Run it to verify it fails**

```bash
docker compose exec backend pytest domains/accounts/tests/test_management_commands.py -v
```

Expected: `CommandError: Unknown command: 'issue_verification_token'`.

- [ ] **Step 3: Write the command**

Create `backend/domains/accounts/management/__init__.py` (empty),
`backend/domains/accounts/management/commands/__init__.py` (empty), and
`backend/domains/accounts/management/commands/issue_verification_token.py`:

```python
"""Issue a verification token and print it. Development and testing only.

Tokens are stored hashed, so the token that was emailed cannot be recovered.
This command issues a NEW one instead. It is the supported way for the
Playwright flow to complete verification without scraping the console email
adapter's log output.

This is a management command rather than an API endpoint deliberately: it is
reachable only by someone who can already execute inside the container, so it
grants no new capability to a network attacker. The DEBUG guard is a second
lock on the same door.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from domains.accounts import services, tokens
from domains.accounts.models import EmailVerificationToken, User


class Command(BaseCommand):
    help = "Issue and print an email-verification token for an address (DEBUG only)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("email", type=str)

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("issue_verification_token is only available when DEBUG is true.")

        email = str(options["email"]).strip().lower()
        user = User.objects.filter(email=email).first()
        if user is None:
            raise CommandError(f"No account for {email}.")

        _, raw_token = tokens.issue(
            EmailVerificationToken,
            user=user,
            lifetime=services.VERIFICATION_LIFETIME,
            now=timezone.now(),
        )
        # Bare token on stdout so a caller can capture it without parsing.
        self.stdout.write(raw_token)
```

- [ ] **Step 4: Run the command tests to verify they pass**

```bash
docker compose exec backend pytest domains/accounts/tests/test_management_commands.py -v
```

Expected: 4 passed.

- [ ] **Step 5: Write the end-to-end spec**

Create `frontend/e2e/identity.spec.ts`:

```ts
import { execFileSync } from 'node:child_process'

import { expect, test } from '@playwright/test'

/**
 * The full identity flow against the real running stack.
 *
 * Email in development uses the console adapter (Task 5), so the verification
 * link is only in the backend's log. Rather than scraping logs, this test asks
 * the backend to issue a fresh token via a DEBUG-only management command.
 * Tokens are stored hashed, so recovering the emailed one is impossible by
 * design — issuing a new one is the correct workaround, not a shortcut.
 */
function issueVerificationToken(email: string): string {
  const output = execFileSync(
    'docker',
    ['compose', 'exec', '-T', 'backend', 'python', 'manage.py', 'issue_verification_token', email],
    { cwd: '..', encoding: 'utf-8' },
  )
  return output.trim()
}

function uniqueEmail(prefix: string): string {
  return `${prefix}-${Date.now()}-${Math.floor(Math.random() * 10_000)}@example.test`
}

const PASSWORD = 'e2e-password-12345'

test('register, verify, sign in, invite a member, and sign out', async ({ page }) => {
  const owner = uniqueEmail('owner')
  const invitee = uniqueEmail('invitee')
  const organizationName = `E2E Org ${Date.now()}`

  // --- register -------------------------------------------------------------
  await page.goto('/register')
  await page.getByLabel('Email').fill(owner)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByLabel('Organization name').fill(organizationName)
  await page.getByRole('button', { name: 'Create account' }).click()

  await expect(page.getByRole('heading', { name: 'Check your email' })).toBeVisible()

  // --- an unverified account cannot sign in ---------------------------------
  await page.goto('/login')
  await page.getByLabel('Email').fill(owner)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('alert')).toBeVisible()
  await expect(page.getByRole('button', { name: 'Resend the verification email' })).toBeVisible()

  // --- verify ---------------------------------------------------------------
  const token = issueVerificationToken(owner)
  await page.goto(`/verify?token=${encodeURIComponent(token)}`)
  await expect(page.getByTestId('verify-result')).toContainText('confirmed')

  // --- a single-use token cannot be replayed --------------------------------
  await page.goto(`/verify?token=${encodeURIComponent(token)}`)
  await expect(page.getByTestId('verify-result')).not.toContainText('confirmed')

  // --- sign in and reach the protected page ---------------------------------
  await page.goto('/login')
  await page.getByLabel('Email').fill(owner)
  await page.getByLabel('Password').fill(PASSWORD)
  await page.getByRole('button', { name: 'Sign in' }).click()

  await expect(page.getByRole('heading', { name: 'System status' })).toBeVisible()
  await expect(page.getByTestId('signed-in-as')).toContainText(owner)

  // The session cookies must be unreadable by JavaScript, or the whole
  // httpOnly-cookie decision in the spec bought nothing.
  const cookies = await page.context().cookies()
  const access = cookies.find((cookie) => cookie.name === 'access')
  expect(access?.httpOnly).toBe(true)
  expect(await page.evaluate(() => document.cookie)).not.toContain('access=')

  // --- registration made the registrant an Owner ----------------------------
  await page.getByRole('link', { name: 'Organizations' }).click()
  await expect(page.getByText(organizationName)).toBeVisible()
  await expect(page.getByText('Owner')).toBeVisible()

  // --- invite a member ------------------------------------------------------
  await page.getByRole('link', { name: 'Members' }).first().click()
  await expect(page.getByRole('heading', { name: /^Members of / })).toBeVisible()

  await page.getByLabel('Invite by email').fill(invitee)
  await page.getByRole('button', { name: 'Send invitation' }).click()

  await expect(page.getByText(invitee)).toBeVisible()
  await expect(page.getByText('invited')).toBeVisible()

  // --- sign out -------------------------------------------------------------
  await page.goto('/')
  await page.getByRole('button', { name: 'Sign out' }).click()
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()

  // The protected route must not be reachable after logout.
  await page.goto('/')
  await expect(page.getByRole('heading', { name: 'Sign in' })).toBeVisible()
})
```

- [ ] **Step 6: Run the end-to-end suite on the host**

```bash
cd frontend && pnpm test:e2e
```

Expected: 2 passed — the Phase 1 health smoke test and the identity flow. If the
identity spec fails at `issueVerificationToken`, confirm `docker` resolves on
the host and that the spec's `cwd: '..'` points at the repository root, which is
where `compose.yaml` lives.

- [ ] **Step 7: Verify every acceptance condition from a clean state**

This is the acceptance gate. Reporting Phase 2 complete without every line below
passing is a false claim.

```bash
docker compose down -v
docker compose up -d --build
docker compose ps
bash scripts/test.sh
```

Then walk the spec's acceptance conditions explicitly and record the evidence
for each in `sprint_status.md`:

```bash
# httpOnly cookies and CSRF rejection
curl -s -i -c /tmp/jar -X POST http://localhost:8000/api/v1/auth/login/ \
  -H 'Content-Type: application/json' \
  -d '{"email":"a@example.com","password":"pw"}' | grep -i 'set-cookie'
# expected: access= and refresh= both carrying HttpOnly

curl -s -o /dev/null -w "no-csrf:%{http_code}\n" -b /tmp/jar \
  -X POST http://localhost:8000/api/v1/auth/logout/
# expected: no-csrf:403

# a foreign organization is 404, not 403
curl -s -o /dev/null -w "foreign-org:%{http_code}\n" -b /tmp/jar \
  http://localhost:8000/api/v1/orgs/not-yours/members/
# expected: foreign-org:404

# password reset says the same thing either way
curl -s -o /dev/null -w "known:%{http_code}\n" -X POST \
  http://localhost:8000/api/v1/auth/forgot-password/ \
  -H 'Content-Type: application/json' -d '{"email":"a@example.com"}'
curl -s -o /dev/null -w "unknown:%{http_code}\n" -X POST \
  http://localhost:8000/api/v1/auth/forgot-password/ \
  -H 'Content-Type: application/json' -d '{"email":"nobody@example.com"}'
# expected: both 204

# rate limiting bites
for i in $(seq 1 20); do
  curl -s -o /dev/null -w "%{http_code} " -X POST http://localhost:8000/api/v1/auth/login/ \
    -H 'Content-Type: application/json' -d '{"email":"a@example.com","password":"wrong"}'
done; echo
# expected: 429 appears before the twentieth attempt
```

The domain-level conditions — last-owner removal refused, single-use tokens,
custom role creation and assignment, 403 for a missing permission — are already
proven by the pytest suite that `scripts/test.sh` ran. Note the specific test
names in `sprint_status.md` rather than re-running them by hand.

- [ ] **Step 8: Update `sprint_status.md`**

Replace the file entirely:

```markdown
# Sprint Status

**Active sprint:** None — Phase 2 closed, Phase 3 not yet started
**Spec:** [docs/superpowers/specs/2026-07-22-phase-2-identity-and-access-design.md](docs/superpowers/specs/2026-07-22-phase-2-identity-and-access-design.md)

## Objective

Phase 2 delivered the identity layer: a custom email-identified `User`,
registration with email verification, JWT-in-httpOnly-cookie sessions with CSRF and
rotating refresh tokens, organizations with memberships and database-stored org-scoped
roles, backend-enforced authorization, and the React auth and org-management shell.
See `sprint_history.md` for the full Phase 2 record.

## Current priority

Brainstorm and write the spec for Phase 3 — Billing, then write its implementation
plan. Do not begin implementation before the spec is approved. The `EmailSender`
provider boundary and the now-enforced vendor-SDK import contract are the patterns
Paystack must follow.

## Completed

Phase 2, Tasks 1–21. Recorded in `sprint_history.md`.

## Work in progress

None.

## Blockers

None.

## Acceptance conditions

Verified with the stack running from a clean state
(`docker compose down -v && docker compose up -d --build`) as part of Task 21:

- [x] A user can register, receive a verification email through the `EmailSender`
  interface, verify, and log in — `domains/accounts/tests/test_registration.py` plus the
  Playwright `identity.spec.ts` flow against the real stack
- [x] Registration creates an organization with the registrant as Owner —
  `domains/organizations/tests/`, and `identity.spec.ts` asserts the Owner row renders
- [x] `access` and `refresh` cookies are set `httpOnly`; a request without `X-CSRFToken`
  on an unsafe method is rejected — `Set-Cookie` carried `HttpOnly` on both; the
  CSRF-less `POST /api/v1/auth/logout/` returned 403
- [x] A refresh rotates the token and blacklists the previous one; a replayed refresh
  token is rejected — `api/v1/tests/` covers rotation and replay
- [x] An org admin can create a custom role, assign permissions from the catalogue, and
  assign that role to a member — `domains/organizations/tests/` and the role editor's
  Vitest suite
- [x] An endpoint requiring a permission the caller lacks returns 403; an endpoint for an
  organization the caller does not belong to returns 404 — `foreign-org:404` observed
- [x] Removing the last active Owner of an organization is refused by the domain service
  — `domains/organizations/tests/`
- [x] Password reset requests return 204 for both known and unknown addresses — both
  returned 204
- [x] Auth endpoints are rate limited — repeated failed logins returned 429
- [x] The React app protects routes, renders permission-gated UI, and manages members and
  roles — Vitest suites for `ProtectedRoute`, `usePermission`, the member list, and the
  role editor
- [x] The import contract fails the build if a domain module imports a vendor SDK —
  `backend/tests/test_architecture.py`
- [x] `.env.example` documents every new environment variable
- [x] `scripts/test.sh` passes in full, including the Playwright end-to-end flow — ends
  `All checks passed.`

## Test status

`scripts/test.sh` (and `scripts/test.ps1`) pass against the seven-service stack, verified
from a clean `docker compose down -v` state as part of Phase 2 close-out (Task 21).

```bash
docker compose up -d
bash scripts/test.sh          # or: powershell -File scripts/test.ps1
```
```

- [ ] **Step 9: Append the Phase 2 entry to `sprint_history.md`**

Insert **above** the existing `## Phase 1 — Project Foundation` heading (newest
first). Fill the bracketed items from what actually happened — an entry with the
brackets left in is not a record.

```markdown
## Phase 2 — Identity and Access

**Dates:** 2026-07-22 to [completion date]

### Scope completed

Custom email-identified `User` model, hashed single-use tokens, registration and email
verification, authentication and password change/reset, the `EmailSender` provider
boundary with console and SMTP adapters, the shared API foundation (error envelope,
pagination, OpenAPI), cookie-based JWT authentication with rotation and blacklisting,
CSRF, auth-endpoint throttling, organizations with memberships and org-scoped
database-stored roles, the code-declared permission catalogue, `HasOrgPermission` and the
org-scoped API surface, the vendor-SDK import contract, and the React auth and
org-management shell plus Astro entry points.

### Decisions made

- **JWT in httpOnly cookies, issued in the delivery layer.** The domain's
  `authenticate()` returns a user and knows nothing about tokens, so a product can swap to
  opaque sessions without touching a domain module. The cost is a mandatory CSRF story.
- **Refresh rotation with blacklisting**, which is what makes logout a real
  server-side revocation rather than a cookie deletion.
- **One shared in-flight refresh promise in the API client.** Under rotation, N parallel
  refreshes invalidate each other; coalescing is a correctness requirement, not an
  optimisation.
- **404, not 403, for an organization the caller does not belong to.** A 403 confirms the
  organization exists.
- **`domains/access` split out from `domains/organizations`**, so Phase 3 extends one
  permission catalogue instead of editing check sites.
- **`react-router` added as the one new frontend dependency**, overriding the plan's
  original "no new frontend dependencies" constraint. Hand-rolling routing for eight
  screens is more code and worse code.
- **A DEBUG-only `issue_verification_token` management command** for the Playwright flow,
  rather than scraping the console email adapter's log output. Tokens are stored hashed,
  so the emailed plaintext genuinely cannot be recovered — that property was preserved
  rather than weakened for the test's convenience.

### Problems encountered

[Record what actually went wrong. The record of failures is the useful part — see the
Phase 1 entry for the level of detail expected.]

### Deferred work

- Social and OAuth login — the `domains/accounts` authentication seam is what makes this
  cheap to add; nothing in Phase 2 blocks it.
- Multi-factor authentication.
- Session and device management (listing and revoking individual sessions).
- Audit logging of identity events.
- Email templating and per-user notification preferences — Phase 4.
- SCIM and directory sync.
- Ownership transfer as an explicit operation, distinct from role assignment.

### Technical debt

- [Fill in from implementation.]

### Lessons learned

- [Fill in from implementation.]

### Recommended next steps

Phase 3 — Billing. Brainstorm and write a spec before implementing. Plans, subscriptions,
entitlements, payment records, Paystack integration, and webhook processing. Billing
attaches to the `Organization`, and the `billing.*` permissions extend the same catalogue
in `domains/access`. Paystack must sit behind a provider interface the domain declares —
the vendor-SDK import contract added in Task 9 now fails the build if it does not.
```

- [ ] **Step 10: Update `AGENTS.md`**

Three sections are now out of date.

Replace the closing paragraph of "The provider boundary rule" — the one
beginning "**This rule is not yet automatically enforced.**" — with:

```markdown
**This rule is enforced.** `backend/pyproject.toml`'s import-linter `forbidden` contract
plus the AST-based check in `backend/tests/test_architecture.py` fail the build if a
module under `domains/` imports a vendor SDK (`jwt`, `rest_framework_simplejwt`,
`smtplib`, `django.core.mail`). Adding a new provider means adding its package to that
list in the same change, not afterwards. `domains/accounts/ports.py` declares the
`EmailSender` protocol and `integrations/email/` implements it — that is the worked
example to copy for Paystack in Phase 3.
```

Add to the "Authorization" section, below the existing Phase 1 exception:

```markdown
**Phase 2 shape.** Org-scoped endpoints carry the organization in the URL
(`/api/v1/orgs/<slug>/...`). `backend/api/v1/permissions.py`'s `HasOrgPermission` resolves
the slug to a membership and calls `domains.access.resolve_permissions`; it makes no
decisions of its own. A request for an organization the caller is not a member of returns
**404, not 403** — a 403 confirms the organization exists.

The frontend's `usePermission` hook and `<ProtectedRoute>` are UX affordances. The
permission list they read is a copy of what the backend resolved; the backend re-derives
it on every request. Never treat either as the reason an action is safe.
```

Add to "Version pins":

```markdown
- **`djangorestframework-simplejwt>=5.5,<5.6`** and **`drf-spectacular>=0.30,<0.31`**
  (`backend/pyproject.toml`). simplejwt brings PyJWT transitively — do not pin PyJWT
  separately.
- **`react-router@^8.2.0`** (`frontend/package.json`). The single package; the old
  `react-router-dom` split was retired in v7.
```

- [ ] **Step 11: Update `CLAUDE.md`**

Replace the "Current state" section:

```markdown
## Current state

Phases 1 and 2 are complete. The repository contains a working walking skeleton — seven
Compose services, a layered Django backend with enforced import contracts, a React
frontend, an Astro website, Celery worker and beat — plus the full identity layer:
email-identified users, registration with email verification, JWT-in-httpOnly-cookie
sessions with CSRF and rotating refresh tokens, organizations with memberships and
org-scoped database-stored roles, backend-enforced authorization, and the React auth and
org-management shell.

Next: Phase 3 — Billing. Read `sprint_status.md` for the current priority.
```

Add to the backend command block, below the existing `pytest` lines:

```markdown
docker compose exec backend pytest domains/accounts -v                # the accounts domain
docker compose exec backend pytest domains/organizations -v           # organizations and roles
docker compose exec backend python manage.py createsuperuser          # email is the identifier
docker compose exec backend python manage.py issue_verification_token you@example.com  # DEBUG only
docker compose exec backend python manage.py spectacular --file /dev/stdout            # OpenAPI schema
```

Add to the "Architectural rules" list:

```markdown
- **Org-scoped authorization goes through `HasOrgPermission`**, which resolves the
  `<slug>` in the URL and delegates to `domains/access`. A request for an organization the
  caller does not belong to returns 404, not 403. The frontend's `usePermission` hook is a
  UX affordance and never the security control.
```

- [ ] **Step 12: Run the full gate one last time**

```bash
bash scripts/test.sh
```

Expected: `All checks passed.`

- [ ] **Step 13: Commit**

```bash
git add backend/domains/accounts/management backend/domains/accounts/tests/test_management_commands.py frontend/e2e/identity.spec.ts AGENTS.md CLAUDE.md sprint_status.md sprint_history.md
git commit -m "docs: close out Phase 2 and hand off to Phase 3"
```

---
