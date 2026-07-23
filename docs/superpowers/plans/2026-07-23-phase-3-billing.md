# Phase 3 — Billing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver product-defined plans, an org-scoped subscription lifecycle the template owns end to end (trials, renewal, grace, expiry, cancel, plan changes with proration), entitlements product code can check, payment/invoice records, Paystack behind a swappable `PaymentGateway` boundary, and signature-verified webhook processing.

**Architecture:** Two new Django domains — `domains/billing/` (plans, entitlement catalogue + resolution, the subscription state machine) and `domains/payments/` (payment methods, payments, invoices, webhook events, the `PaymentGateway` port). Paystack is a hand-rolled `httpx` adapter in `integrations/paystack/`, injected at the delivery layer. Delivery lives in `api/v1/billing/`; recurring work in `tasks/billing.py` on Celery beat. Everything follows the Phase 2 patterns: pure keyword-only domain services with injected infra and an injected `now`, `@transaction.atomic` + `select_for_update` for read-modify-write invariants, coded error envelopes, CSRF-protected cookie-authed views, and business logic proven in `domains/*/tests` with fakes.

**Tech Stack:** Django 5.2 LTS, DRF, drf-spectacular, Celery, PostgreSQL, `httpx` (new), React + Vitest + Playwright, Astro, Docker Compose.

**Spec:** [docs/superpowers/specs/2026-07-23-phase-3-billing-design.md](../specs/2026-07-23-phase-3-billing-design.md) (read it, including the two Amendments).

## Global Constraints

Copied verbatim from the spec, AGENTS.md, and CLAUDE.md. Every task's requirements implicitly include these.

- **Layering:** `domains/**` must not import `api`, `tasks`, `integrations`, `rest_framework`, `rest_framework_simplejwt`, `jwt`, `celery`, `httpx`, nor Django's delivery layer (`django.http`, `django.shortcuts`, `django.views`, `django.urls`, `django.template`, `django.core.mail`, `smtplib`). Domains may import plain `django` (ORM). `api/**` and `tasks/**` compose domains; never the reverse. Both `test_import_contracts_hold` and `test_domains_do_not_import_delivery_or_vendor_sdks` must stay green.
- **Provider boundary:** business logic imports the `PaymentGateway` *port* (`domains/payments/ports.py`); the Paystack SDK/HTTP code lives only in `integrations/paystack/`, injected from `api/`/`tasks/`. Adding a provider means adding it to the forbidden contract in the same commit.
- **Business rules live in `domains/`.** Views, serializers, tasks, components, middleware orchestrate; they never decide.
- **Money is integer minor units** (kobo/cents), never floats. Amounts are always computed server-side from the `Plan`, never accepted from the client.
- **Authorization is backend-enforced.** `billing.view` / `billing.manage` via `HasOrgPermission`. A foreign/nonexistent resource returns **404**, not 403 (no enumeration). Frontend gating is UX only.
- **Domain services:** module-level functions, keyword-only args (`def f(*, ...)`), `now: dt.datetime` passed in (never `timezone.now()` inside a domain), infra passed as a Protocol-typed param, mutators `@transaction.atomic`, raise domain errors from `errors.py` (never HTTP).
- **Row-locking:** any read-modify-write invariant uses `transaction.atomic()` + `select_for_update()`, materialized to a list where a set is locked, paired with a DB constraint as backstop.
- **Models:** implicit `BigAutoField` PK; `created_at = DateTimeField(default=timezone.now)` (not `auto_now_add`); FK to org via the concrete `Organization`, FK to user via `settings.AUTH_USER_MODEL`; `TextChoices` enums; `Meta.ordering` always set; constraints named `uniq_...`; `__str__` on every model.
- **Env:** every environment-varying value read in `config/settings/base.py` via `django-environ` with a safe dev default, documented in `.env.example`, and confirmed delivered to the process that reads it. Secrets `default=""`; `prod.py` fails loudly. Renewal tasks run in the worker — `PAYSTACK_SECRET_KEY` must reach it.
- **Dependencies are a two-step change:** edit `backend/pyproject.toml`, run `uv lock` (commit `uv.lock`), then `docker compose build backend && docker compose up -d backend --force-recreate -V`.
- **Testing:** business logic through `domains/` with fakes, not the API; api tests assert status/envelope/pagination shape only. `docker compose exec backend pytest ...` runs the suite. `--ds=config.settings.test` is already pinned.
- **Git:** work on `feat/phase-3-billing` (already created). Conventional Commits. Each commit leaves the suite green.

---

## File structure

**New — backend domain `billing`:**
- `backend/domains/billing/{__init__,apps}.py`, `catalogue.py`, `models.py`, `services.py`, `errors.py`, `migrations/`, `tests/`
**New — backend domain `payments`:**
- `backend/domains/payments/{__init__,apps}.py`, `models.py`, `services.py`, `ports.py`, `errors.py`, `migrations/`, `tests/`
**New — Paystack integration:**
- `backend/integrations/paystack/{__init__,gateway,signature,stub}.py`, tests in `backend/integrations/tests/test_paystack.py`
**New — delivery:**
- `backend/api/v1/billing/{__init__,urls,views,serializers,exceptions}.py`, `webhook.py`, `context.py`, tests in `backend/api/v1/billing/tests/`
**New — tasks:** `backend/tasks/billing.py`, `backend/tasks/tests/test_billing_tasks.py`
**New — mgmt command:** `backend/domains/billing/management/commands/emit_paystack_webhook.py` (e2e signing helper)
**New — frontend:** `frontend/src/api/billing.ts`, `frontend/src/pages/billing/BillingPage.tsx` (+ `.test.tsx`), `frontend/src/pages/billing/CheckoutReturnPage.tsx`, generated `frontend/src/api/schema.d.ts`
**New — website:** `website/src/pages/pricing.astro`
**New — e2e:** `frontend/e2e/billing.spec.ts`
**Modified:** `backend/domains/access/catalogue.py` (+ test), a data migration under `backend/domains/organizations/migrations/`, `backend/config/settings/base.py` + `prod.py`, `backend/pyproject.toml` (importlinter + httpx dep + uv.lock), `backend/tests/test_architecture.py`, `backend/config/settings/base.py` `INSTALLED_APPS`, `backend/config/celery.py` (beat schedule), `backend/config/urls.py` won't change; `backend/api/v1/urls.py` (register billing), `.env.example`, `compose.yaml` (website `INTERNAL_API_BASE_URL`), `scripts/test.sh` + `scripts/test.ps1` (worker env guard + gen-types step), `frontend/package.json` (openapi-typescript + scripts), `frontend/src/App.tsx` (routes), `sprint_status.md`, `sprint_history.md`.

---

## Task 1: `billing.*` permissions + data migration for existing orgs

**Files:**
- Modify: `backend/domains/access/catalogue.py`
- Modify: `backend/domains/access/tests/test_catalogue.py`
- Create: `backend/domains/organizations/migrations/0003_grant_billing_permissions.py`
- Test: `backend/domains/organizations/tests/test_billing_permission_backfill.py`

**Interfaces:**
- Produces: `catalogue.BILLING_VIEW = "billing.view"`, `catalogue.BILLING_MANAGE = "billing.manage"`; both in `catalogue.ALL`; `BILLING_VIEW` in `catalogue.VIEW_PERMISSIONS` (ends `.view`).

- [ ] **Step 1: Write the failing catalogue test.** In `test_catalogue.py`, extend the exact-set assertion to include the two new strings and add:

```python
def test_billing_permissions_are_present():
    assert catalogue.BILLING_VIEW == "billing.view"
    assert catalogue.BILLING_MANAGE == "billing.manage"
    assert {"billing.view", "billing.manage"} <= catalogue.ALL
    assert "billing.view" in catalogue.VIEW_PERMISSIONS
    assert "billing.manage" not in catalogue.VIEW_PERMISSIONS
```

- [ ] **Step 2: Run it, expect FAIL.** `docker compose exec backend pytest domains/access/tests/test_catalogue.py -q` → fails (attributes missing, ALL set mismatch).

- [ ] **Step 3: Add the constants** in `catalogue.py`, following the existing `Final` + `MappingProxyType` idiom:

```python
BILLING_VIEW: Final = "billing.view"
BILLING_MANAGE: Final = "billing.manage"
```
Add to the `PERMISSIONS` mapping with labels `"View billing, subscription, and payment history"` and `"Manage the subscription: subscribe, change plan, cancel"`. `ALL` and `VIEW_PERMISSIONS` derive automatically — no other edit.

- [ ] **Step 4: Run catalogue tests, expect PASS.**

- [ ] **Step 5: Write the failing backfill test.** In `test_billing_permission_backfill.py` (`pytestmark = pytest.mark.django_db`), create an org the normal way, then delete the two billing rows from its system roles to simulate a pre-Phase-3 org, run the migration's function, and assert they are restored:

```python
import pytest
from django.apps import apps
from domains.access import catalogue
from domains.organizations import services
from domains.organizations.models import RolePermission, Role

pytestmark = pytest.mark.django_db


def _perms(org, role_name):
    role = Role.objects.get(organization=org, name=role_name, is_system=True)
    return set(RolePermission.objects.filter(role=role).values_list("permission", flat=True))


def test_backfill_grants_billing_to_existing_system_roles(owner):
    org = services.create_organization(name="Acme", owner=owner, now=__import__("datetime").datetime(2026,1,1,tzinfo=__import__("datetime").UTC))
    # Simulate a pre-Phase-3 org: strip billing rows that fresh seeding now adds.
    RolePermission.objects.filter(permission__startswith="billing.").delete()
    assert _perms(org, "Owner") & {"billing.view", "billing.manage"} == set()

    from domains.organizations.migrations import _billing_backfill  # helper module-level fn
    _billing_backfill(apps)

    assert {"billing.view", "billing.manage"} <= _perms(org, "Owner")
    assert {"billing.view", "billing.manage"} <= _perms(org, "Admin")
    assert _perms(org, "Member") & {"billing.view", "billing.manage"} == {"billing.view"}
```

- [ ] **Step 6: Run it, expect FAIL** (migration + helper absent).

- [ ] **Step 7: Write the data migration.** `0003_grant_billing_permissions.py` — depend on the latest `organizations` migration and on `access` (none; access is code). Use the historical `RolePermission`/`Role` models via `apps.get_model`. Grant per system-role-name, idempotently with `get_or_create`:

```python
from django.db import migrations

_GRANTS = {
    "Owner": ("billing.view", "billing.manage"),
    "Admin": ("billing.view", "billing.manage"),
    "Member": ("billing.view",),
}


def _billing_backfill(apps, schema_editor=None):
    Role = apps.get_model("organizations", "Role")
    RolePermission = apps.get_model("organizations", "RolePermission")
    for role in Role.objects.filter(is_system=True, name__in=_GRANTS):
        for permission in _GRANTS[role.name]:
            RolePermission.objects.get_or_create(role=role, permission=permission)


def _reverse(apps, schema_editor=None):
    RolePermission = apps.get_model("organizations", "RolePermission")
    RolePermission.objects.filter(permission__startswith="billing.").delete()


class Migration(migrations.Migration):
    dependencies = [("organizations", "0002_invitation_uniq_pending_invitation_per_org_and_email")]
    operations = [migrations.RunPython(_billing_backfill, _reverse)]
```
Confirm the exact predecessor migration name with `ls backend/domains/organizations/migrations/` and adjust the dependency. Expose `_billing_backfill` at module level so the test imports it. (The test's `from domains.organizations.migrations import _billing_backfill` requires re-exporting it in `migrations/__init__.py`, or import from the concrete migration module — adjust the test import to the actual module path once the filename is fixed.)

- [ ] **Step 8: Run migration + backfill tests, expect PASS.** `docker compose exec backend pytest domains/organizations/tests/test_billing_permission_backfill.py domains/access -q`.

- [ ] **Step 9: Apply + full-suite sanity.** `docker compose exec backend python manage.py migrate` then `docker compose exec backend pytest -q` (existing suite still green; the seeding now emits billing rows for new orgs).

- [ ] **Step 10: Commit.**
```bash
git add backend/domains/access/catalogue.py backend/domains/access/tests/test_catalogue.py backend/domains/organizations/migrations/0003_grant_billing_permissions.py backend/domains/organizations/tests/test_billing_permission_backfill.py
git commit -m "feat: add billing.view/billing.manage permissions and backfill existing orgs"
```

---

## Task 2: billing app scaffold + entitlement catalogue

**Files:**
- Create: `backend/domains/billing/__init__.py` (empty), `apps.py`, `catalogue.py`
- Modify: `backend/config/settings/base.py` (`INSTALLED_APPS`)
- Test: `backend/domains/billing/tests/__init__.py`, `backend/domains/billing/tests/test_catalogue.py`

**Interfaces:**
- Produces:
  - `EntitlementType` enum (`LIMIT`, `BOOLEAN`); `UNLIMITED: Final[int] = -1`
  - `Entitlement` frozen dataclass: `key: str`, `label: str`, `type: EntitlementType`, `default: int | bool`
  - `ENTITLEMENTS: Mapping[str, Entitlement]`; `ALL: frozenset[str]`
  - `SEATS = "seats"`, `API_ACCESS = "api_access"` (placeholder catalogue entries a product replaces)
  - `validate(key) -> None` raises `UnknownEntitlement`; `get(key) -> Entitlement`; `coerce(key, raw: str) -> int | bool`; `serialize(key, value: int | bool) -> str`

- [ ] **Step 1: Write the failing test** `test_catalogue.py` (no DB):

```python
import pytest
from domains.billing import catalogue


def test_placeholder_entitlements_declared():
    assert catalogue.SEATS in catalogue.ALL
    assert catalogue.API_ACCESS in catalogue.ALL
    assert catalogue.get(catalogue.SEATS).default == 1
    assert catalogue.get(catalogue.API_ACCESS).default is False


def test_coerce_roundtrips_by_type():
    assert catalogue.coerce(catalogue.SEATS, "5") == 5
    assert catalogue.coerce(catalogue.SEATS, str(catalogue.UNLIMITED)) == catalogue.UNLIMITED
    assert catalogue.coerce(catalogue.API_ACCESS, "true") is True
    assert catalogue.coerce(catalogue.API_ACCESS, "false") is False
    assert catalogue.serialize(catalogue.API_ACCESS, True) == "true"
    assert catalogue.serialize(catalogue.SEATS, 5) == "5"


def test_unknown_entitlement_rejected():
    with pytest.raises(catalogue.UnknownEntitlement):
        catalogue.validate("nope")


def test_mapping_is_immutable():
    with pytest.raises(TypeError):
        catalogue.ENTITLEMENTS["x"] = None  # type: ignore[index]
```

- [ ] **Step 2: Run it, expect FAIL** (module missing).

- [ ] **Step 3: Create the app scaffold.** `apps.py`:
```python
from django.apps import AppConfig


class BillingConfig(AppConfig):
    name = "domains.billing"
    label = "billing"
    default_auto_field = "django.db.models.BigAutoField"
```
Add `"domains.billing"` to `INSTALLED_APPS` in `base.py` (next to `"domains.organizations"`).

- [ ] **Step 4: Write `catalogue.py`,** mirroring `domains/access/catalogue.py` (leaf module — imports nothing from `domains/`):

```python
"""The entitlement vocabulary: what a plan grants and how product code reads it.

Products replace SEATS / API_ACCESS with their real entitlements. Each entry has a
type and a DEFAULT — the free-tier floor returned when an org has no active
subscription, so resolve_entitlement always yields a definitive answer.

Imports nothing from domains/ — a leaf, like domains/access/catalogue.py.
"""
from __future__ import annotations

import dataclasses
import enum
from collections.abc import Iterable, Mapping
from types import MappingProxyType
from typing import Final


class UnknownEntitlement(Exception):
    """An entitlement key not in the catalogue."""


class EntitlementType(enum.Enum):
    LIMIT = "limit"      # a non-negative integer; UNLIMITED (-1) means no cap
    BOOLEAN = "boolean"  # a feature on/off flag


UNLIMITED: Final[int] = -1


@dataclasses.dataclass(frozen=True)
class Entitlement:
    key: str
    label: str
    type: EntitlementType
    default: int | bool


SEATS: Final = "seats"
API_ACCESS: Final = "api_access"

ENTITLEMENTS: Final[Mapping[str, Entitlement]] = MappingProxyType(
    {
        SEATS: Entitlement(SEATS, "Included member seats", EntitlementType.LIMIT, 1),
        API_ACCESS: Entitlement(API_ACCESS, "Programmatic API access", EntitlementType.BOOLEAN, False),
    }
)

ALL: Final[frozenset[str]] = frozenset(ENTITLEMENTS)


def validate(key: str) -> None:
    if key not in ENTITLEMENTS:
        raise UnknownEntitlement(key)


def validate_all(keys: Iterable[str]) -> frozenset[str]:
    validated = frozenset(keys)
    for key in sorted(validated):
        validate(key)
    return validated


def get(key: str) -> Entitlement:
    validate(key)
    return ENTITLEMENTS[key]


def coerce(key: str, raw: str) -> int | bool:
    entry = get(key)
    if entry.type is EntitlementType.BOOLEAN:
        return raw == "true"
    return int(raw)


def serialize(key: str, value: int | bool) -> str:
    entry = get(key)
    if entry.type is EntitlementType.BOOLEAN:
        return "true" if value else "false"
    return str(int(value))
```

- [ ] **Step 5: Run catalogue tests, expect PASS.** `docker compose exec backend pytest domains/billing/tests/test_catalogue.py -q`.

- [ ] **Step 6: Commit.**
```bash
git add backend/domains/billing/ backend/config/settings/base.py
git commit -m "feat: billing app scaffold and entitlement catalogue"
```

---

## Task 3: Plan and PlanEntitlement models

**Files:**
- Create: `backend/domains/billing/models.py`, `backend/domains/billing/errors.py`
- Create: `backend/domains/billing/services.py` (add `set_plan_entitlement`)
- Create: `backend/domains/billing/migrations/__init__.py`, `0001_initial.py` (generated)
- Test: `backend/domains/billing/tests/conftest.py`, `test_plan.py`

**Interfaces:**
- Produces: `Plan` (with `Interval` TextChoices, `amount` minor units, `trial_days`, `is_active`, `is_public`, `group`), `PlanEntitlement`; `errors.UnknownEntitlement` re-raise or reuse catalogue's; `services.set_plan_entitlement(*, plan, key, value) -> PlanEntitlement` validating `key` against the catalogue and storing `catalogue.serialize(...)`.

- [ ] **Step 1: Write the failing test** `test_plan.py`:

```python
import pytest
from domains.billing import catalogue, services
from domains.billing.models import Plan, PlanEntitlement

pytestmark = pytest.mark.django_db


def _plan(**kw):
    defaults = dict(group="pro", slug="pro-monthly", name="Pro", interval=Plan.Interval.MONTHLY,
                    amount=500000, currency="NGN")
    return Plan.objects.create(**{**defaults, **kw})


def test_plan_created_with_minor_units():
    plan = _plan()
    assert plan.amount == 500000
    assert str(plan)  # __str__ defined


def test_set_entitlement_validates_against_catalogue():
    plan = _plan()
    services.set_plan_entitlement(plan=plan, key=catalogue.SEATS, value=10)
    row = PlanEntitlement.objects.get(plan=plan, key=catalogue.SEATS)
    assert row.value == "10"


def test_set_entitlement_rejects_unknown_key():
    plan = _plan()
    with pytest.raises(catalogue.UnknownEntitlement):
        services.set_plan_entitlement(plan=plan, key="bogus", value=1)


def test_group_interval_unique():
    _plan()
    from django.db import IntegrityError
    with pytest.raises(IntegrityError):
        _plan(slug="pro-monthly-2")  # same group+interval
```

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Write `models.py`:**

```python
from __future__ import annotations

from django.db import models
from django.utils import timezone


class Plan(models.Model):
    """A sellable unit: a tier at one billing interval and price (minor units)."""

    class Interval(models.TextChoices):
        MONTHLY = "monthly", "Monthly"
        ANNUAL = "annual", "Annual"

    group = models.SlugField(max_length=100, help_text="Pairs the monthly/annual variants of one tier.")
    slug = models.SlugField(max_length=120, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    interval = models.CharField(max_length=10, choices=Interval.choices)
    amount = models.PositiveBigIntegerField(help_text="Integer minor units (kobo/cents).")
    currency = models.CharField(max_length=3, default="NGN")
    trial_days = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_public = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["display_order", "amount"]
        constraints = [
            models.UniqueConstraint(fields=["group", "interval"], name="uniq_plan_group_interval"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.interval})"


class PlanEntitlement(models.Model):
    """A plan's value for one entitlement key. Key validated against the catalogue in services."""

    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="entitlements")
    key = models.CharField(max_length=100)
    value = models.CharField(max_length=50)

    class Meta:
        ordering = ["key"]
        constraints = [
            models.UniqueConstraint(fields=["plan", "key"], name="uniq_plan_entitlement"),
        ]

    def __str__(self) -> str:
        return f"{self.plan.slug}:{self.key}={self.value}"
```

- [ ] **Step 4: Write `services.py`** initial content:

```python
from __future__ import annotations

from django.db import transaction

from domains.billing import catalogue
from domains.billing.models import Plan, PlanEntitlement


@transaction.atomic
def set_plan_entitlement(*, plan: Plan, key: str, value: int | bool) -> PlanEntitlement:
    """Set (or update) a plan's value for one catalogue entitlement key."""
    catalogue.validate(key)
    row, _ = PlanEntitlement.objects.update_or_create(
        plan=plan, key=key, defaults={"value": catalogue.serialize(key, value)}
    )
    return row
```

- [ ] **Step 5: Make migrations.** `docker compose exec backend python manage.py makemigrations billing`. Verify `0001_initial.py` created with both models + the unique constraint.

- [ ] **Step 6: Run tests, expect PASS.** `docker compose exec backend pytest domains/billing/tests/test_plan.py -q`.

- [ ] **Step 7: Commit.**
```bash
git add backend/domains/billing/models.py backend/domains/billing/services.py backend/domains/billing/errors.py backend/domains/billing/migrations backend/domains/billing/tests
git commit -m "feat: Plan and PlanEntitlement models with catalogue-validated entitlements"
```

---

## Task 4: Subscription model + one-active-per-org constraint

**Files:**
- Modify: `backend/domains/billing/models.py`
- Create: `backend/domains/billing/migrations/0002_subscription.py` (generated)
- Test: `backend/domains/billing/tests/test_subscription_model.py`

**Interfaces:**
- Produces: `Subscription` with `Status` TextChoices (`INCOMPLETE`, `TRIALING`, `ACTIVE`, `PAST_DUE`, `CANCELED`, `EXPIRED`); module-level `NON_TERMINAL_STATUSES` and `ACCESS_STATUSES` frozensets in `models.py`; FK `organization`, FK `plan` (PROTECT), nullable `pending_plan`, period/trial/grace/cancel fields. Partial unique constraint `uniq_active_subscription_per_org` over `organization` where `status in NON_TERMINAL_STATUSES`.

- [ ] **Step 1: Write the failing test** `test_subscription_model.py`:

```python
import datetime as dt
import pytest
from django.db import IntegrityError
from domains.billing.models import Plan, Subscription, NON_TERMINAL_STATUSES, ACCESS_STATUSES

pytestmark = pytest.mark.django_db
T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def plan():
    return Plan.objects.create(group="pro", slug="pro-monthly", name="Pro",
                               interval=Plan.Interval.MONTHLY, amount=500000, currency="NGN")


def test_status_sets_defined():
    assert ACCESS_STATUSES == {"trialing", "active", "past_due"}
    assert "canceled" not in NON_TERMINAL_STATUSES and "expired" not in NON_TERMINAL_STATUSES
    assert {"incomplete", "trialing", "active", "past_due"} == NON_TERMINAL_STATUSES


def test_one_non_terminal_subscription_per_org(org, plan):
    Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.ACTIVE)
    with pytest.raises(IntegrityError):
        Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.INCOMPLETE)


def test_terminal_subscriptions_do_not_collide(org, plan):
    Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.EXPIRED)
    Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.CANCELED)
    Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.ACTIVE)  # ok
```
(The `org` fixture comes from `domains/organizations/tests/conftest.py`; import it into `domains/billing/tests/conftest.py` the way the organizations tests reuse the accounts conftest — re-export `org`/`owner` fixtures.)

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Add to `models.py`:**

```python
from django.conf import settings  # add to imports
from domains.organizations.models import Organization  # domain->domain import, allowed


class Subscription(models.Model):
    class Status(models.TextChoices):
        INCOMPLETE = "incomplete", "Incomplete"
        TRIALING = "trialing", "Trialing"
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past due"
        CANCELED = "canceled", "Canceled"
        EXPIRED = "expired", "Expired"

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.INCOMPLETE)
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    trial_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    canceled_at = models.DateTimeField(null=True, blank=True)
    grace_until = models.DateTimeField(null=True, blank=True)
    pending_plan = models.ForeignKey(Plan, on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="pending_subscriptions")
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization"],
                condition=models.Q(status__in=["incomplete", "trialing", "active", "past_due"]),
                name="uniq_active_subscription_per_org",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization.slug}:{self.plan.slug}:{self.status}"


NON_TERMINAL_STATUSES = frozenset(
    {Subscription.Status.INCOMPLETE, Subscription.Status.TRIALING,
     Subscription.Status.ACTIVE, Subscription.Status.PAST_DUE}
)
ACCESS_STATUSES = frozenset(
    {Subscription.Status.TRIALING, Subscription.Status.ACTIVE, Subscription.Status.PAST_DUE}
)
```
Note: keep the literal `status__in=[...]` list in the constraint (migrations must not import the frozensets) but assert in the test they match.

- [ ] **Step 4: Make migrations,** `makemigrations billing`. Confirm `0002_subscription.py` includes `swappable_dependency` is *not* needed (no user FK) but it depends on `organizations` `0001`. Verify the partial `UniqueConstraint` with `condition` is present.

- [ ] **Step 5: Run tests, expect PASS.**

- [ ] **Step 6: Commit.**
```bash
git add backend/domains/billing/models.py backend/domains/billing/migrations backend/domains/billing/tests
git commit -m "feat: Subscription model with one-active-per-org partial unique constraint"
```

---

## Task 5: payments app — models

**Files:**
- Create: `backend/domains/payments/{__init__,apps}.py`, `models.py`, `errors.py`, `migrations/__init__.py`
- Modify: `backend/config/settings/base.py` (`INSTALLED_APPS` += `"domains.payments"`)
- Test: `backend/domains/payments/tests/{__init__,conftest}.py`, `test_models.py`

**Interfaces:**
- Produces: `PaymentMethod`, `Payment` (`Status`, `Purpose` TextChoices; **unique** `provider_reference`), `Invoice`, `WebhookEvent` (unique `(provider, event_id)`).

- [ ] **Step 1: Write the failing test** `test_models.py`:

```python
import pytest
from django.db import IntegrityError
from domains.payments.models import Payment, WebhookEvent

pytestmark = pytest.mark.django_db


def test_provider_reference_is_unique(org):
    Payment.objects.create(organization=org, amount=500000, currency="NGN",
                           status=Payment.Status.SUCCESS, purpose=Payment.Purpose.INITIAL,
                           provider_reference="ref_1")
    with pytest.raises(IntegrityError):
        Payment.objects.create(organization=org, amount=500000, currency="NGN",
                               status=Payment.Status.SUCCESS, purpose=Payment.Purpose.RENEWAL,
                               provider_reference="ref_1")


def test_webhook_event_dedup_key(org):
    WebhookEvent.objects.create(provider="paystack", event_id="evt_1", event_type="charge.success", payload={})
    with pytest.raises(IntegrityError):
        WebhookEvent.objects.create(provider="paystack", event_id="evt_1", event_type="charge.success", payload={})
```

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Scaffold app** (`apps.py` label `payments`, add to `INSTALLED_APPS`) and write `models.py`:

```python
from __future__ import annotations

from django.db import models
from django.utils import timezone

from domains.organizations.models import Organization


class PaymentMethod(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="payment_methods")
    provider = models.CharField(max_length=20, default="paystack")
    authorization_code = models.CharField(max_length=100)
    customer_code = models.CharField(max_length=100, blank=True)
    last4 = models.CharField(max_length=4)
    card_type = models.CharField(max_length=20, blank=True)
    exp_month = models.CharField(max_length=2, blank=True)
    exp_year = models.CharField(max_length=4, blank=True)
    is_default = models.BooleanField(default=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.organization.slug}:{self.provider}:****{self.last4}"


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"
        REFUNDED = "refunded", "Refunded"

    class Purpose(models.TextChoices):
        INITIAL = "initial", "Initial"
        RENEWAL = "renewal", "Renewal"
        PLAN_CHANGE = "plan_change", "Plan change"

    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="payments")
    subscription = models.ForeignKey("billing.Subscription", on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="payments")
    amount = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    purpose = models.CharField(max_length=12, choices=Purpose.choices)
    provider = models.CharField(max_length=20, default="paystack")
    provider_reference = models.CharField(max_length=100, unique=True)
    failure_reason = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.provider_reference}:{self.status}"


class Invoice(models.Model):
    organization = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="invoices")
    subscription = models.ForeignKey("billing.Subscription", on_delete=models.SET_NULL, null=True, blank=True,
                                     related_name="invoices")
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="invoices")
    number = models.CharField(max_length=30, unique=True)
    amount = models.PositiveBigIntegerField()
    currency = models.CharField(max_length=3)
    period_start = models.DateTimeField(null=True, blank=True)
    period_end = models.DateTimeField(null=True, blank=True)
    line_items = models.JSONField(default=list)
    issued_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-issued_at"]

    def __str__(self) -> str:
        return self.number


class WebhookEvent(models.Model):
    provider = models.CharField(max_length=20, default="paystack")
    event_id = models.CharField(max_length=100)
    event_type = models.CharField(max_length=50)
    payload = models.JSONField()
    received_at = models.DateTimeField(default=timezone.now)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-received_at"]
        constraints = [
            models.UniqueConstraint(fields=["provider", "event_id"], name="uniq_webhook_event"),
        ]

    def __str__(self) -> str:
        return f"{self.provider}:{self.event_id}:{self.event_type}"
```
In `payments/tests/conftest.py`, re-export the `org`/`owner` fixtures (import from `domains.organizations.tests.conftest`).

- [ ] **Step 4: makemigrations payments,** confirm cross-app dependency on `billing` (for the `Subscription` string FK) is recorded.

- [ ] **Step 5: Run tests, expect PASS.**

- [ ] **Step 6: Commit.**
```bash
git add backend/domains/payments backend/config/settings/base.py
git commit -m "feat: payments models (PaymentMethod, Payment, Invoice, WebhookEvent)"
```

---

## Task 6: entitlement resolution service

**Files:**
- Modify: `backend/domains/billing/services.py`
- Test: `backend/domains/billing/tests/test_entitlements.py`

**Interfaces:**
- Produces: `services.current_subscription(*, organization) -> Subscription | None` (the single non-terminal subscription, or None); `services.resolve_entitlement(*, organization, key) -> int | bool`.

- [ ] **Step 1: Write the failing test** `test_entitlements.py`:

```python
import datetime as dt
import pytest
from domains.billing import catalogue, services
from domains.billing.models import Plan, Subscription

pytestmark = pytest.mark.django_db


@pytest.fixture
def pro():
    plan = Plan.objects.create(group="pro", slug="pro-monthly", name="Pro",
                               interval=Plan.Interval.MONTHLY, amount=500000, currency="NGN")
    services.set_plan_entitlement(plan=plan, key=catalogue.SEATS, value=10)
    services.set_plan_entitlement(plan=plan, key=catalogue.API_ACCESS, value=True)
    return plan


def test_no_subscription_returns_free_tier_default(org):
    assert services.resolve_entitlement(organization=org, key=catalogue.SEATS) == 1
    assert services.resolve_entitlement(organization=org, key=catalogue.API_ACCESS) is False


def test_active_subscription_returns_plan_value(org, pro):
    Subscription.objects.create(organization=org, plan=pro, status=Subscription.Status.ACTIVE)
    assert services.resolve_entitlement(organization=org, key=catalogue.SEATS) == 10
    assert services.resolve_entitlement(organization=org, key=catalogue.API_ACCESS) is True


def test_grace_retains_entitlements(org, pro):
    Subscription.objects.create(organization=org, plan=pro, status=Subscription.Status.PAST_DUE)
    assert services.resolve_entitlement(organization=org, key=catalogue.SEATS) == 10


def test_expired_falls_back_to_default(org, pro):
    Subscription.objects.create(organization=org, plan=pro, status=Subscription.Status.EXPIRED)
    assert services.resolve_entitlement(organization=org, key=catalogue.SEATS) == 1
```

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Implement in `services.py`:**

```python
from domains.billing.models import ACCESS_STATUSES, NON_TERMINAL_STATUSES, PlanEntitlement, Subscription


def current_subscription(*, organization) -> Subscription | None:
    """The org's single non-terminal subscription, or None. The partial unique
    constraint guarantees at most one, so .first() is exact, not lossy."""
    return (
        Subscription.objects.filter(organization=organization, status__in=NON_TERMINAL_STATUSES)
        .select_related("plan")
        .first()
    )


def resolve_entitlement(*, organization, key: str) -> int | bool:
    """The org's value for an entitlement: the plan's value while the subscription
    grants access (trialing/active/past_due), else the catalogue's free-tier default."""
    entry = catalogue.get(key)
    subscription = current_subscription(organization=organization)
    if subscription is not None and subscription.status in ACCESS_STATUSES:
        row = PlanEntitlement.objects.filter(plan=subscription.plan, key=key).first()
        if row is not None:
            return catalogue.coerce(key, row.value)
    return entry.default
```

- [ ] **Step 4: Run tests, expect PASS.**

- [ ] **Step 5: Commit.**
```bash
git add backend/domains/billing/services.py backend/domains/billing/tests/test_entitlements.py
git commit -m "feat: entitlement resolution with free-tier default and grace retention"
```

---

## Task 7: subscription lifecycle — checkout, activation, period helpers

**Files:**
- Modify: `backend/domains/billing/services.py`, `backend/domains/billing/errors.py`
- Test: `backend/domains/billing/tests/test_lifecycle_activation.py`

**Interfaces:**
- Produces:
  - `errors.BillingError` (base), `errors.AlreadySubscribed`, `errors.NoActiveSubscription`, `errors.NoPaymentMethod`
  - `services.period_end(*, start, interval) -> dt.datetime` (monthly = +1 month via `dateutil`-free calendar math; annual = +1 year)
  - `services.start_checkout(*, organization, plan, now) -> Subscription` → creates a subscription in `INCOMPLETE` (or `TRIALING` when `plan.trial_days > 0`, setting `trial_end = now + trial_days`); raises `AlreadySubscribed` if a non-terminal one exists
  - `services.activate_from_charge(*, subscription, now) -> Subscription` → sets `ACTIVE`, `current_period_start = now`, `current_period_end = period_end(now, interval)`

- [ ] **Step 1: Write the failing test** `test_lifecycle_activation.py`:

```python
import datetime as dt
import pytest
from domains.billing import errors, services
from domains.billing.models import Plan, Subscription

pytestmark = pytest.mark.django_db
T0 = dt.datetime(2026, 1, 15, 12, 0, tzinfo=dt.UTC)


def _plan(trial_days=0):
    return Plan.objects.create(group="pro", slug=f"pro-{trial_days}", name="Pro",
                               interval=Plan.Interval.MONTHLY, amount=500000, currency="NGN",
                               trial_days=trial_days)


def test_checkout_without_trial_is_incomplete(org):
    sub = services.start_checkout(organization=org, plan=_plan(), now=T0)
    assert sub.status == Subscription.Status.INCOMPLETE
    assert sub.trial_end is None


def test_checkout_with_trial_is_trialing(org):
    sub = services.start_checkout(organization=org, plan=_plan(trial_days=14), now=T0)
    assert sub.status == Subscription.Status.TRIALING
    assert sub.trial_end == dt.datetime(2026, 1, 29, 12, 0, tzinfo=dt.UTC)


def test_double_checkout_rejected(org):
    services.start_checkout(organization=org, plan=_plan(), now=T0)
    with pytest.raises(errors.AlreadySubscribed):
        services.start_checkout(organization=org, plan=_plan(trial_days=1), now=T0)


def test_activation_sets_active_period(org):
    sub = services.start_checkout(organization=org, plan=_plan(), now=T0)
    sub = services.activate_from_charge(subscription=sub, now=T0)
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.current_period_start == T0
    assert sub.current_period_end == dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)


def test_period_end_month_rollover_clamps_day():
    start = dt.datetime(2026, 1, 31, 12, 0, tzinfo=dt.UTC)
    assert services.period_end(start=start, interval=Plan.Interval.MONTHLY) == dt.datetime(2026, 2, 28, 12, 0, tzinfo=dt.UTC)
```

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Write `errors.py`:**

```python
from __future__ import annotations


class BillingError(Exception):
    """Base for billing domain errors."""


class AlreadySubscribed(BillingError):
    """The organization already has a non-terminal subscription."""


class NoActiveSubscription(BillingError):
    """The organization has no non-terminal subscription."""


class NoPaymentMethod(BillingError):
    """No saved authorization to charge."""


class SamePlan(BillingError):
    """A plan change targeting the current plan."""
```

- [ ] **Step 4: Implement in `services.py`** (add `import datetime as dt` and a `calendar`-based month adder — no new dependency):

```python
import calendar
import datetime as dt
from django.db import transaction
from domains.billing import errors


def _add_months(start: dt.datetime, months: int) -> dt.datetime:
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return start.replace(year=year, month=month, day=day)


def period_end(*, start: dt.datetime, interval: str) -> dt.datetime:
    if interval == Plan.Interval.ANNUAL:
        return _add_months(start, 12)
    return _add_months(start, 1)


@transaction.atomic
def start_checkout(*, organization, plan: Plan, now: dt.datetime) -> Subscription:
    if current_subscription(organization=organization) is not None:
        raise errors.AlreadySubscribed()
    if plan.trial_days > 0:
        return Subscription.objects.create(
            organization=organization, plan=plan, status=Subscription.Status.TRIALING,
            trial_end=now + dt.timedelta(days=plan.trial_days), created_at=now, updated_at=now,
        )
    return Subscription.objects.create(
        organization=organization, plan=plan, status=Subscription.Status.INCOMPLETE,
        created_at=now, updated_at=now,
    )


@transaction.atomic
def activate_from_charge(*, subscription: Subscription, now: dt.datetime) -> Subscription:
    subscription.status = Subscription.Status.ACTIVE
    subscription.current_period_start = now
    subscription.current_period_end = period_end(start=now, interval=subscription.plan.interval)
    subscription.grace_until = None
    subscription.updated_at = now
    subscription.save(update_fields=["status", "current_period_start", "current_period_end",
                                     "grace_until", "updated_at"])
    return subscription
```

- [ ] **Step 5: Run tests, expect PASS.**

- [ ] **Step 6: Commit.**
```bash
git add backend/domains/billing/services.py backend/domains/billing/errors.py backend/domains/billing/tests/test_lifecycle_activation.py
git commit -m "feat: subscription checkout and activation with calendar-correct periods"
```

---

## Task 8: subscription lifecycle — renewal, grace, expiry, trial-end, cancel

**Files:**
- Modify: `backend/domains/billing/services.py`
- Test: `backend/domains/billing/tests/test_lifecycle_transitions.py`

**Interfaces:**
- Produces:
  - `services.subscriptions_due_for_renewal(*, now) -> QuerySet` (`status=ACTIVE`, `current_period_end <= now`, not `cancel_at_period_end` past end)
  - `services.subscriptions_with_trial_ended(*, now) -> QuerySet` (`status=TRIALING`, `trial_end <= now`)
  - `services.subscriptions_in_expired_grace(*, now) -> QuerySet` (`status=PAST_DUE`, `grace_until <= now`)
  - `services.renew_success(*, subscription, now) -> Subscription` (apply `pending_plan` if set, extend period, `ACTIVE`)
  - `services.charge_failed(*, subscription, now, grace_days) -> Subscription` (`PAST_DUE`, set `grace_until`)
  - `services.expire(*, subscription, now) -> Subscription` (`EXPIRED`)
  - `services.cancel(*, subscription, now, at_period_end: bool) -> Subscription`
  - `services.finalize_scheduled_cancellation(*, subscription, now)` used by renewal when `cancel_at_period_end`

Use `select_for_update` inside each mutator to lock the subscription row (renewal and webhook can race). Show `renew_success` and `charge_failed` fully; the rest follow the same shape.

- [ ] **Step 1: Write the failing test** `test_lifecycle_transitions.py` — one test per transition:

```python
import datetime as dt
import pytest
from domains.billing import services
from domains.billing.models import Plan, Subscription

pytestmark = pytest.mark.django_db
T0 = dt.datetime(2026, 1, 15, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def plan():
    return Plan.objects.create(group="pro", slug="pro-monthly", name="Pro",
                               interval=Plan.Interval.MONTHLY, amount=500000, currency="NGN")


def _active(org, plan, end):
    return Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.ACTIVE,
                                       current_period_start=T0, current_period_end=end)


def test_renewal_extends_period(org, plan):
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub = services.renew_success(subscription=sub, now=end)
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.current_period_end == dt.datetime(2026, 3, 15, 12, 0, tzinfo=dt.UTC)


def test_pending_downgrade_applied_on_renewal(org, plan):
    cheaper = Plan.objects.create(group="basic", slug="basic-monthly", name="Basic",
                                  interval=Plan.Interval.MONTHLY, amount=100000, currency="NGN")
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub.pending_plan = cheaper
    sub.save(update_fields=["pending_plan"])
    sub = services.renew_success(subscription=sub, now=end)
    assert sub.plan_id == cheaper.id
    assert sub.pending_plan is None


def test_failed_charge_enters_grace(org, plan):
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub = services.charge_failed(subscription=sub, now=end, grace_days=3)
    assert sub.status == Subscription.Status.PAST_DUE
    assert sub.grace_until == end + dt.timedelta(days=3)


def test_grace_expiry(org, plan):
    sub = Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.PAST_DUE,
                                      grace_until=T0)
    sub = services.expire(subscription=sub, now=T0)
    assert sub.status == Subscription.Status.EXPIRED


def test_cancel_at_period_end_stays_active(org, plan):
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub = services.cancel(subscription=sub, now=T0, at_period_end=True)
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.cancel_at_period_end is True


def test_immediate_cancel(org, plan):
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub = services.cancel(subscription=sub, now=T0, at_period_end=False)
    assert sub.status == Subscription.Status.CANCELED
    assert sub.canceled_at == T0


def test_renewal_of_scheduled_cancel_expires(org, plan):
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub.cancel_at_period_end = True
    sub.save(update_fields=["cancel_at_period_end"])
    sub = services.finalize_scheduled_cancellation(subscription=sub, now=end)
    assert sub.status == Subscription.Status.EXPIRED
```

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Implement** in `services.py`. All mutators lock the row first:

```python
def _locked(subscription: Subscription) -> Subscription:
    return Subscription.objects.select_for_update().get(pk=subscription.pk)


def subscriptions_due_for_renewal(*, now):
    return Subscription.objects.filter(status=Subscription.Status.ACTIVE, current_period_end__lte=now)


def subscriptions_with_trial_ended(*, now):
    return Subscription.objects.filter(status=Subscription.Status.TRIALING, trial_end__lte=now)


def subscriptions_in_expired_grace(*, now):
    return Subscription.objects.filter(status=Subscription.Status.PAST_DUE, grace_until__lte=now)


@transaction.atomic
def renew_success(*, subscription, now):
    sub = _locked(subscription)
    if sub.pending_plan_id is not None:
        sub.plan = sub.pending_plan
        sub.pending_plan = None
    start = sub.current_period_end or now
    sub.status = Subscription.Status.ACTIVE
    sub.current_period_start = start
    sub.current_period_end = period_end(start=start, interval=sub.plan.interval)
    sub.grace_until = None
    sub.updated_at = now
    sub.save(update_fields=["plan", "pending_plan", "status", "current_period_start",
                            "current_period_end", "grace_until", "updated_at"])
    return sub


@transaction.atomic
def charge_failed(*, subscription, now, grace_days):
    sub = _locked(subscription)
    sub.status = Subscription.Status.PAST_DUE
    sub.grace_until = now + dt.timedelta(days=grace_days)
    sub.updated_at = now
    sub.save(update_fields=["status", "grace_until", "updated_at"])
    return sub


@transaction.atomic
def expire(*, subscription, now):
    sub = _locked(subscription)
    sub.status = Subscription.Status.EXPIRED
    sub.updated_at = now
    sub.save(update_fields=["status", "updated_at"])
    return sub


@transaction.atomic
def cancel(*, subscription, now, at_period_end):
    sub = _locked(subscription)
    if at_period_end:
        sub.cancel_at_period_end = True
    else:
        sub.status = Subscription.Status.CANCELED
        sub.canceled_at = now
    sub.updated_at = now
    sub.save(update_fields=["cancel_at_period_end", "status", "canceled_at", "updated_at"])
    return sub


@transaction.atomic
def finalize_scheduled_cancellation(*, subscription, now):
    sub = _locked(subscription)
    sub.status = Subscription.Status.EXPIRED
    sub.canceled_at = now
    sub.updated_at = now
    sub.save(update_fields=["status", "canceled_at", "updated_at"])
    return sub
```

- [ ] **Step 4: Run tests, expect PASS.**

- [ ] **Step 5: Add a lock-proof test** (query capture) mirroring the organizations pattern — assert `renew_success` issues a `FOR UPDATE`:

```python
from django.db import connection
from django.test.utils import CaptureQueriesContext


def test_renewal_locks_the_row(org, plan):
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    with CaptureQueriesContext(connection) as ctx:
        services.renew_success(subscription=sub, now=end)
    assert any("FOR UPDATE" in q["sql"].upper() for q in ctx.captured_queries)
```

- [ ] **Step 6: Run, expect PASS. Commit.**
```bash
git add backend/domains/billing/services.py backend/domains/billing/tests/test_lifecycle_transitions.py
git commit -m "feat: renewal, grace, expiry, trial-end, and cancellation transitions"
```

---

## Task 9: plan change with proration

**Files:**
- Modify: `backend/domains/billing/services.py`, `backend/domains/billing/errors.py`
- Test: `backend/domains/billing/tests/test_plan_change.py`

**Interfaces:**
- Produces:
  - `services.proration_amount(*, old_plan, new_plan, period_start, period_end, now) -> int` — the immediate charge for an upgrade, in minor units. Formula: `remaining_fraction = max(0, (period_end - now) / (period_end - period_start))`; `delta = new_plan.amount - old_plan.amount`; `charge = round(remaining_fraction * delta)` using banker's-rounding-free integer rounding (`int(Decimal(...).quantize(0, ROUND_HALF_UP))`); never negative (returns 0 when `delta <= 0`).
  - `services.change_plan(*, subscription, new_plan, now) -> tuple[Subscription, int]` — **upgrade** (`new_plan.amount > old.amount`): switch `plan` now, keep the same `current_period_end`, return `(sub, proration_charge)`. **Downgrade** (`new_plan.amount <= old.amount`, and different plan): set `pending_plan = new_plan`, return `(sub, 0)`. Raise `errors.SamePlan` if `new_plan == old`. The delivery layer performs the actual charge for a positive amount, then calls `record_payment`.

**Design note (rounding):** all money is integer minor units; the only division is the remaining-time fraction. Compute with `decimal.Decimal` and `ROUND_HALF_UP`, then cast to `int`. Document that a product may switch to `ROUND_DOWN` (never overcharge) by changing one constant.

- [ ] **Step 1: Write the failing test** `test_plan_change.py`:

```python
import datetime as dt
import pytest
from domains.billing import errors, services
from domains.billing.models import Plan, Subscription

pytestmark = pytest.mark.django_db
START = dt.datetime(2026, 1, 1, 0, 0, tzinfo=dt.UTC)
END = dt.datetime(2026, 1, 31, 0, 0, tzinfo=dt.UTC)  # 30-day period


@pytest.fixture
def basic():
    return Plan.objects.create(group="basic", slug="basic-m", name="Basic",
                               interval=Plan.Interval.MONTHLY, amount=100000, currency="NGN")


@pytest.fixture
def pro():
    return Plan.objects.create(group="pro", slug="pro-m", name="Pro",
                               interval=Plan.Interval.MONTHLY, amount=500000, currency="NGN")


def _sub(org, plan):
    return Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.ACTIVE,
                                       current_period_start=START, current_period_end=END)


def test_upgrade_charges_prorated_remainder(org, basic, pro):
    sub = _sub(org, basic)
    halfway = dt.datetime(2026, 1, 16, 0, 0, tzinfo=dt.UTC)  # 15 of 30 days left
    sub, charge = services.change_plan(subscription=sub, new_plan=pro, now=halfway)
    # 15/30 * (500000-100000) = 200000
    assert charge == 200000
    assert sub.plan_id == pro.id
    assert sub.current_period_end == END  # period unchanged on upgrade


def test_upgrade_at_period_end_charges_zero(org, basic, pro):
    sub = _sub(org, basic)
    sub, charge = services.change_plan(subscription=sub, new_plan=pro, now=END)
    assert charge == 0


def test_downgrade_schedules_pending(org, basic, pro):
    sub = _sub(org, pro)
    sub, charge = services.change_plan(subscription=sub, new_plan=basic, now=START)
    assert charge == 0
    assert sub.pending_plan_id == basic.id
    assert sub.plan_id == pro.id  # unchanged until renewal


def test_same_plan_rejected(org, pro):
    sub = _sub(org, pro)
    with pytest.raises(errors.SamePlan):
        services.change_plan(subscription=sub, new_plan=pro, now=START)


def test_proration_rounds_half_up(org):
    # remaining fraction 1/3, delta 100 -> 33.33 -> 33
    old = Plan.objects.create(group="a", slug="a", name="A", interval=Plan.Interval.MONTHLY, amount=0, currency="NGN")
    new = Plan.objects.create(group="b", slug="b", name="B", interval=Plan.Interval.MONTHLY, amount=100, currency="NGN")
    p_start = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
    p_end = dt.datetime(2026, 1, 4, tzinfo=dt.UTC)  # 3 days
    now = dt.datetime(2026, 1, 3, tzinfo=dt.UTC)     # 1 day left
    assert services.proration_amount(old_plan=old, new_plan=new, period_start=p_start, period_end=p_end, now=now) == 33
```

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Implement:**

```python
from decimal import Decimal, ROUND_HALF_UP

_PRORATION_ROUNDING = ROUND_HALF_UP  # product may switch to ROUND_DOWN to never overcharge


def proration_amount(*, old_plan, new_plan, period_start, period_end, now):
    delta = new_plan.amount - old_plan.amount
    if delta <= 0:
        return 0
    total = (period_end - period_start).total_seconds()
    remaining = max(0.0, (period_end - now).total_seconds())
    if total <= 0:
        return 0
    fraction = Decimal(remaining) / Decimal(total)
    charge = (fraction * Decimal(delta)).quantize(Decimal(1), rounding=_PRORATION_ROUNDING)
    return int(charge)


@transaction.atomic
def change_plan(*, subscription, new_plan, now):
    sub = _locked(subscription)
    if new_plan.id == sub.plan_id:
        raise errors.SamePlan()
    if new_plan.amount > sub.plan.amount:
        charge = proration_amount(old_plan=sub.plan, new_plan=new_plan,
                                  period_start=sub.current_period_start, period_end=sub.current_period_end, now=now)
        sub.plan = new_plan
        sub.pending_plan = None
        sub.updated_at = now
        sub.save(update_fields=["plan", "pending_plan", "updated_at"])
        return sub, charge
    sub.pending_plan = new_plan
    sub.updated_at = now
    sub.save(update_fields=["pending_plan", "updated_at"])
    return sub, 0
```

- [ ] **Step 4: Run tests, expect PASS.**

- [ ] **Step 5: Commit.**
```bash
git add backend/domains/billing/services.py backend/domains/billing/errors.py backend/domains/billing/tests/test_plan_change.py
git commit -m "feat: plan change with immediate-upgrade proration and scheduled downgrade"
```

---

## Task 10: payments domain — port, fake, and services

**Files:**
- Create: `backend/domains/payments/ports.py`
- Modify: `backend/domains/payments/services.py`, `backend/domains/payments/errors.py`
- Create: `backend/domains/payments/tests/conftest.py` (FakePaymentGateway)
- Test: `backend/domains/payments/tests/test_services.py`

**Interfaces:**
- Produces (`ports.py`):
  - frozen dataclasses `InitializedTransaction(authorization_url: str, reference: str)`, `ChargeResult(success: bool, reference: str, amount: int, authorization_code: str, customer_code: str, last4: str, card_type: str, exp_month: str, exp_year: str, failure_reason: str)`
  - `PaymentGateway(Protocol)` with `initialize_transaction(*, amount, currency, email, reference, metadata) -> InitializedTransaction`, `verify_transaction(*, reference) -> ChargeResult`, `charge_authorization(*, amount, currency, email, authorization_code, reference) -> ChargeResult`, `verify_webhook_signature(*, raw_body: bytes, signature: str) -> bool`
- Produces (`services.py`):
  - `record_payment(*, organization, subscription, amount, currency, purpose, provider_reference, status, failure_reason="", now) -> Payment` — idempotent on `provider_reference` via `select_for_update`; returns the existing row unchanged if the reference is already recorded
  - `save_authorization(*, organization, result: ChargeResult, now) -> PaymentMethod`
  - `create_invoice(*, organization, subscription, payment, period_start, period_end, line_items, now) -> Invoice` (generates a sequential-ish unique `number`)
  - `record_webhook_event(*, provider, event_id, event_type, payload, now) -> tuple[WebhookEvent, bool]` — `(event, created)`; `created=False` means a duplicate/replay

- [ ] **Step 1: Write the FakePaymentGateway** in `payments/tests/conftest.py`:

```python
import dataclasses
from domains.payments import ports


@dataclasses.dataclass
class _Call:
    name: str
    kwargs: dict


class FakePaymentGateway:
    """Records calls and returns canned results. Satisfies ports.PaymentGateway."""

    def __init__(self, *, succeed: bool = True, valid_signature: bool = True):
        self.calls: list[_Call] = []
        self.succeed = succeed
        self.valid_signature = valid_signature

    def initialize_transaction(self, *, amount, currency, email, reference, metadata):
        self.calls.append(_Call("initialize", locals_without_self(locals())))
        return ports.InitializedTransaction(authorization_url=f"https://pay.test/{reference}", reference=reference)

    def _result(self, reference, amount):
        return ports.ChargeResult(
            success=self.succeed, reference=reference, amount=amount,
            authorization_code="AUTH_test", customer_code="CUS_test", last4="4242",
            card_type="visa", exp_month="12", exp_year="2030",
            failure_reason="" if self.succeed else "declined",
        )

    def verify_transaction(self, *, reference):
        self.calls.append(_Call("verify", {"reference": reference}))
        return self._result(reference, 0)

    def charge_authorization(self, *, amount, currency, email, authorization_code, reference):
        self.calls.append(_Call("charge", locals_without_self(locals())))
        return self._result(reference, amount)

    def verify_webhook_signature(self, *, raw_body, signature):
        return self.valid_signature


def locals_without_self(d):
    return {k: v for k, v in d.items() if k not in ("self",)}
```

- [ ] **Step 2: Write the failing test** `test_services.py`:

```python
import datetime as dt
import pytest
from domains.payments import services
from domains.payments.models import Payment, PaymentMethod, WebhookEvent
from .conftest import FakePaymentGateway

pytestmark = pytest.mark.django_db
T0 = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)


def test_record_payment_is_idempotent(org):
    first = services.record_payment(organization=org, subscription=None, amount=500000, currency="NGN",
                                    purpose=Payment.Purpose.INITIAL, provider_reference="ref_x",
                                    status=Payment.Status.SUCCESS, now=T0)
    again = services.record_payment(organization=org, subscription=None, amount=500000, currency="NGN",
                                    purpose=Payment.Purpose.INITIAL, provider_reference="ref_x",
                                    status=Payment.Status.SUCCESS, now=T0)
    assert first.pk == again.pk
    assert Payment.objects.filter(provider_reference="ref_x").count() == 1


def test_save_authorization(org):
    result = FakePaymentGateway()._result("ref_y", 500000)
    method = services.save_authorization(organization=org, result=result, now=T0)
    assert method.last4 == "4242"
    assert PaymentMethod.objects.filter(organization=org, is_default=True).count() == 1


def test_webhook_event_dedup(org):
    _, created = services.record_webhook_event(provider="paystack", event_id="e1",
                                               event_type="charge.success", payload={}, now=T0)
    assert created is True
    _, created = services.record_webhook_event(provider="paystack", event_id="e1",
                                               event_type="charge.success", payload={}, now=T0)
    assert created is False
```

- [ ] **Step 3: Run it, expect FAIL.**

- [ ] **Step 4: Write `ports.py`** (frozen dataclasses + Protocol as specified in Interfaces). No SDK types in signatures.

- [ ] **Step 5: Write `services.py`:**

```python
from __future__ import annotations

import datetime as dt
from django.db import IntegrityError, transaction

from domains.payments import ports
from domains.payments.models import Invoice, Payment, PaymentMethod, WebhookEvent


@transaction.atomic
def record_payment(*, organization, subscription, amount, currency, purpose, provider_reference,
                   status, failure_reason="", now):
    existing = Payment.objects.select_for_update().filter(provider_reference=provider_reference).first()
    if existing is not None:
        return existing
    paid_at = now if status == Payment.Status.SUCCESS else None
    return Payment.objects.create(
        organization=organization, subscription=subscription, amount=amount, currency=currency,
        purpose=purpose, provider_reference=provider_reference, status=status,
        failure_reason=failure_reason, created_at=now, paid_at=paid_at,
    )


@transaction.atomic
def save_authorization(*, organization, result: ports.ChargeResult, now) -> PaymentMethod:
    PaymentMethod.objects.filter(organization=organization, is_default=True).update(is_default=False)
    return PaymentMethod.objects.create(
        organization=organization, authorization_code=result.authorization_code,
        customer_code=result.customer_code, last4=result.last4, card_type=result.card_type,
        exp_month=result.exp_month, exp_year=result.exp_year, is_default=True, created_at=now,
    )


def default_payment_method(*, organization) -> PaymentMethod | None:
    return PaymentMethod.objects.filter(organization=organization, is_default=True).first()


@transaction.atomic
def create_invoice(*, organization, subscription, payment, period_start, period_end, line_items, now) -> Invoice:
    number = f"INV-{now:%Y%m}-{payment.pk:08d}"
    return Invoice.objects.create(
        organization=organization, subscription=subscription, payment=payment, number=number,
        amount=payment.amount, currency=payment.currency, period_start=period_start,
        period_end=period_end, line_items=line_items, issued_at=now,
    )


@transaction.atomic
def record_webhook_event(*, provider, event_id, event_type, payload, now):
    try:
        with transaction.atomic():
            event = WebhookEvent.objects.create(
                provider=provider, event_id=event_id, event_type=event_type,
                payload=payload, received_at=now,
            )
        return event, True
    except IntegrityError:
        return WebhookEvent.objects.get(provider=provider, event_id=event_id), False
```

- [ ] **Step 6: Run tests, expect PASS.**

- [ ] **Step 7: Commit.**
```bash
git add backend/domains/payments
git commit -m "feat: payments domain services (idempotent record, authorization, invoice, webhook dedup)"
```

---

## Task 11: import contract — forbid httpx in domains

**Files:**
- Modify: `backend/pyproject.toml` (`forbidden_modules`)
- Modify: `backend/tests/test_architecture.py`
- Test: same file (the deliberate-violation companions)

**Interfaces:**
- Produces: `httpx` blocked from `domains/` by both the import-linter contract and the AST scan; the planted-violation tests updated to include `httpx`.

- [ ] **Step 1: Extend the AST fixture test** in `test_architecture.py` — add an `import httpx` line to the fixture tree used by `test_the_forbidden_import_scan_detects_a_real_violation`, and bump the expected violation count / add `assert any("httpx" in v for v in violations)`. Add `"httpx"` to `FORBIDDEN_MODULE_PREFIXES`.

- [ ] **Step 2: Run architecture tests, expect the fixture test to guide implementation.** `docker compose exec backend pytest tests/test_architecture.py -q`.

- [ ] **Step 3: Add `"httpx"` to `forbidden_modules`** in `pyproject.toml`'s first contract (the domains-forbidden list), alongside `"celery"`.

- [ ] **Step 4: (Optional but recommended) add a planted-probe assertion** mirroring `test_the_import_contract_actually_fails_on_a_violation`: plant `domains/_httpx_probe.py` with `import httpx`, run `lint-imports`, assert non-zero + `"httpx"` in output, remove in `finally`.

- [ ] **Step 5: Run the full architecture suite, expect PASS** (real `domains/` has no `httpx` import yet).

- [ ] **Step 6: Commit.**
```bash
git add backend/pyproject.toml backend/tests/test_architecture.py
git commit -m "test: forbid httpx imports inside domains (provider boundary)"
```

---

## Task 12: Paystack integration adapter + settings + env

**Files:**
- Create: `backend/integrations/paystack/{__init__,gateway,signature,stub}.py`
- Modify: `backend/pyproject.toml` (add `httpx`), `backend/uv.lock`
- Modify: `backend/config/settings/base.py`, `backend/config/settings/prod.py`, `.env.example`
- Test: `backend/integrations/tests/test_paystack.py`

**Interfaces:**
- Produces:
  - `signature.verify(*, raw_body: bytes, signature: str, secret: str) -> bool` — HMAC-SHA512 hex digest compared with `hmac.compare_digest`
  - `StubGateway` — dev/test default implementing `PaymentGateway` deterministically (no network), `verify_webhook_signature` uses `signature.verify` against the configured secret
  - `PaystackGateway` — real adapter using `httpx`, base URL `settings.PAYSTACK_BASE_URL`, bearer `settings.PAYSTACK_SECRET_KEY`; maps Paystack JSON → `ChargeResult`
  - `get_payment_gateway() -> PaymentGateway` factory selecting by `settings.PAYMENT_GATEWAY_ADAPTER` (`"stub"` | `"paystack"`), raising `ImproperlyConfigured` on unknown (mirrors `get_email_sender`)
- Settings added to `base.py`: `PAYMENT_GATEWAY_ADAPTER=env("PAYMENT_GATEWAY_ADAPTER", default="stub")`, `PAYSTACK_SECRET_KEY=env(..., default="")`, `PAYSTACK_PUBLIC_KEY`, `PAYSTACK_BASE_URL=env(..., default="https://api.paystack.co")`, `BILLING_CURRENCY=env(..., default="NGN")`, `BILLING_GRACE_DAYS=env.int(..., default=3)`, `BILLING_CARD_AUTH_AMOUNT=env.int(..., default=5000)` (minor units charged at trial checkout to obtain a reusable authorization — documented simplification; a product may raise/refund it). `prod.py`: add `"PAYSTACK_SECRET_KEY"` to `REQUIRED_SECRETS`.

**Design note:** Paystack has no zero-charge card tokenization. Trials therefore obtain the reusable authorization by charging `BILLING_CARD_AUTH_AMOUNT` at checkout; the first *full* charge happens at trial end. This is documented and swappable.

- [ ] **Step 1: Add the dependency.** Edit `pyproject.toml` `dependencies` → add `"httpx>=0.28,<0.29"`. Run `docker compose exec backend uv lock` (or host `uv lock` in `backend/`), commit `uv.lock`. Rebuild: `docker compose build backend && docker compose up -d backend celery-worker celery-beat --force-recreate -V`.

- [ ] **Step 2: Write the failing signature test** `test_paystack.py`:

```python
import hashlib
import hmac
import pytest
from integrations.paystack import signature
from integrations.paystack.stub import StubGateway


def _sign(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode(), body, hashlib.sha512).hexdigest()


def test_signature_accepts_valid():
    body = b'{"event":"charge.success"}'
    assert signature.verify(raw_body=body, signature=_sign(body, "sek_test"), secret="sek_test") is True


def test_signature_rejects_tampered():
    body = b'{"event":"charge.success"}'
    assert signature.verify(raw_body=body, signature=_sign(b"other", "sek_test"), secret="sek_test") is False


def test_stub_charge_is_deterministic_success():
    gw = StubGateway(secret="sek_test")
    result = gw.charge_authorization(amount=500000, currency="NGN", email="a@b.co",
                                     authorization_code="AUTH", reference="r1")
    assert result.success is True and result.amount == 500000 and result.reference == "r1"
```

- [ ] **Step 3: Run it, expect FAIL.**

- [ ] **Step 4: Write `signature.py`:**

```python
from __future__ import annotations

import hashlib
import hmac


def verify(*, raw_body: bytes, signature: str, secret: str) -> bool:
    expected = hmac.new(secret.encode(), raw_body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(expected, signature)
```

- [ ] **Step 5: Write `stub.py`** (`StubGateway`) implementing the port deterministically, using `signature.verify`. Constructor takes `secret: str`. `initialize_transaction` returns a `pay.test` URL; `charge_authorization`/`verify_transaction` return a successful `ChargeResult` echoing the amount; `verify_webhook_signature` delegates to `signature.verify`.

- [ ] **Step 6: Write `gateway.py`** (`PaystackGateway`) — real `httpx` calls:

```python
from __future__ import annotations

import httpx
from domains.payments import ports
from integrations.paystack import signature


class PaystackGateway:
    """Implements domains.payments.ports.PaymentGateway against Paystack's REST API."""

    def __init__(self, *, secret_key: str, base_url: str):
        self._secret = secret_key
        self._client = httpx.Client(base_url=base_url,
                                    headers={"Authorization": f"Bearer {secret_key}"}, timeout=20.0)

    def initialize_transaction(self, *, amount, currency, email, reference, metadata):
        resp = self._client.post("/transaction/initialize", json={
            "amount": amount, "currency": currency, "email": email,
            "reference": reference, "metadata": metadata,
        })
        resp.raise_for_status()
        data = resp.json()["data"]
        return ports.InitializedTransaction(authorization_url=data["authorization_url"], reference=data["reference"])

    def verify_transaction(self, *, reference):
        resp = self._client.get(f"/transaction/verify/{reference}")
        resp.raise_for_status()
        return self._to_result(resp.json()["data"], reference)

    def charge_authorization(self, *, amount, currency, email, authorization_code, reference):
        resp = self._client.post("/transaction/charge_authorization", json={
            "amount": amount, "currency": currency, "email": email,
            "authorization_code": authorization_code, "reference": reference,
        })
        resp.raise_for_status()
        return self._to_result(resp.json()["data"], reference)

    def verify_webhook_signature(self, *, raw_body, signature: str):
        from integrations.paystack.signature import verify
        return verify(raw_body=raw_body, signature=signature, secret=self._secret)

    @staticmethod
    def _to_result(data, reference):
        auth = data.get("authorization", {}) or {}
        success = data.get("status") == "success"
        return ports.ChargeResult(
            success=success, reference=data.get("reference", reference),
            amount=data.get("amount", 0), authorization_code=auth.get("authorization_code", ""),
            customer_code=(data.get("customer", {}) or {}).get("customer_code", ""),
            last4=auth.get("last4", ""), card_type=auth.get("card_type", ""),
            exp_month=auth.get("exp_month", ""), exp_year=auth.get("exp_year", ""),
            failure_reason="" if success else (data.get("gateway_response", "") or "failed"),
        )
```

- [ ] **Step 7: Write `__init__.py`** factory `get_payment_gateway()` selecting by `settings.PAYMENT_GATEWAY_ADAPTER` (`"stub"` → `StubGateway(secret=settings.PAYSTACK_SECRET_KEY)`, `"paystack"` → `PaystackGateway(secret_key=..., base_url=...)`), `ImproperlyConfigured` otherwise — mirror `integrations/email/__init__.py`.

- [ ] **Step 8: Add settings** to `base.py` (the `PAYMENT_GATEWAY_ADAPTER`/`PAYSTACK_*`/`BILLING_*` block) and `"PAYSTACK_SECRET_KEY"` to `prod.py` `REQUIRED_SECRETS`. Add a `# --- Payments / Billing ---` section to `.env.example` documenting each var with `PAYMENT_GATEWAY_ADAPTER=stub` as the dev default.

- [ ] **Step 9: Add a gateway mapping test** using a mocked `httpx` transport:

```python
def test_paystack_gateway_maps_charge(monkeypatch):
    import httpx
    from integrations.paystack.gateway import PaystackGateway

    def handler(request):
        return httpx.Response(200, json={"data": {"status": "success", "reference": "r1", "amount": 500000,
            "authorization": {"authorization_code": "AUTH", "last4": "4242", "card_type": "visa",
                              "exp_month": "12", "exp_year": "2030"},
            "customer": {"customer_code": "CUS"}}})

    gw = PaystackGateway(secret_key="sek", base_url="https://api.paystack.co")
    gw._client = httpx.Client(transport=httpx.MockTransport(handler), base_url="https://api.paystack.co")
    result = gw.charge_authorization(amount=500000, currency="NGN", email="a@b.co",
                                     authorization_code="AUTH", reference="r1")
    assert result.success and result.last4 == "4242" and result.amount == 500000
```

- [ ] **Step 10: Run integration tests + full suite, expect PASS.** Verify the env guard: `docker compose exec -T backend printenv | grep PAYSTACK_SECRET_KEY`.

- [ ] **Step 11: Commit.**
```bash
git add backend/integrations/paystack backend/integrations/tests/test_paystack.py backend/pyproject.toml backend/uv.lock backend/config/settings/base.py backend/config/settings/prod.py .env.example
git commit -m "feat: Paystack gateway adapter, stub, signature verification, and settings"
```

---

## Task 13: billing API — read endpoints, org context, serializers, URL wiring

**Files:**
- Create: `backend/api/v1/billing/{__init__,urls,views,serializers,exceptions,context}.py`
- Modify: `backend/api/v1/urls.py`
- Test: `backend/api/v1/billing/tests/{__init__,conftest}.py`, `test_read_endpoints.py`

**Interfaces:**
- Produces:
  - `context.get_billing_org(request) -> Organization` — resolves the org from `?organization=<slug>` (like `MeView`), raising `NotFound` if absent/foreign/not-a-member (reuse `HasOrgPermission` for the permission, but the org must be resolved for the query). Prefer routing these under `/orgs/<slug>/billing/...` to reuse `HasOrgPermission` + `get_organization` unchanged — **decision:** route billing under `/api/v1/orgs/<slug>/billing/` so org resolution and 404-not-403 come for free. (This supersedes the spec's flat `/billing/subscription/` sketch; the webhook and public `/plans/` stay flat.)
  - Views: `PlanListView` (`AllowAny`, flat `/api/v1/billing/plans/`), and under `/orgs/<slug>/billing/`: `SubscriptionView` (GET, `billing.view`), `PaymentListView` (GET, `billing.view`), `InvoiceListView` + `InvoiceDetailView` (GET, `billing.view`).
  - `exceptions.py`: `AlreadySubscribedError` (409), `NoActiveSubscriptionError` (404), `SamePlanError` (409), `NoPaymentMethodError` (409) — `CodedAPIException` subclasses.
  - `serializers.py`: `PlanSerializer` (+ nested entitlements), `SubscriptionSerializer` (+ entitlement snapshot), `PaymentSerializer`, `InvoiceSerializer`.

- [ ] **Step 1: Write the failing test** `test_read_endpoints.py` (APIClient + `force_authenticate` for reads; use the `owner`/`org` fixtures):

```python
import pytest
from rest_framework.test import APIClient
from domains.billing.models import Plan, Subscription

pytestmark = pytest.mark.django_db


@pytest.fixture
def client(owner):
    api = APIClient(); api.force_authenticate(user=owner); return api


def test_plans_list_is_public():
    Plan.objects.create(group="pro", slug="pro-m", name="Pro", interval=Plan.Interval.MONTHLY,
                        amount=500000, currency="NGN", is_public=True)
    resp = APIClient().get("/api/v1/billing/plans/")
    assert resp.status_code == 200
    assert resp.json()["results"][0]["slug"] == "pro-m"


def test_subscription_requires_membership(client, org):
    resp = client.get(f"/api/v1/orgs/{org.slug}/billing/subscription/")
    assert resp.status_code == 200
    assert resp.json()["subscription"] is None  # no sub yet; entitlements at free-tier defaults
    assert resp.json()["entitlements"]["seats"] == 1


def test_subscription_foreign_org_is_404(client):
    resp = client.get("/api/v1/orgs/does-not-exist/billing/subscription/")
    assert resp.status_code == 404
```

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Implement** `serializers.py`, `exceptions.py`, `views.py` (read views), `urls.py` (`app_name = "billing"`; flat `plans/` + a nested `urls` module included from `orgs/urls.py` OR a second include). Register in `api/v1/urls.py`: `path("billing/", include("api.v1.billing.urls"))` for the flat routes, and add the org-scoped billing routes under the existing `orgs/` include (add `path("<slug:slug>/billing/", include("api.v1.billing.org_urls"))` in `orgs/urls.py`). Views use `HasOrgPermission(catalogue.BILLING_VIEW)` and `get_organization(request)`; the subscription view builds the entitlement snapshot via `billing_services.resolve_entitlement` over `billing_catalogue.ALL`.

- [ ] **Step 4: Run tests, expect PASS.**

- [ ] **Step 5: Schema smoke.** `docker compose exec backend curl -s -H "Accept: application/vnd.oai.openapi+json" localhost:8000/api/v1/schema/ | head -c 100` returns an OpenAPI doc (endpoints appear).

- [ ] **Step 6: Commit.**
```bash
git add backend/api/v1/billing backend/api/v1/urls.py backend/api/v1/orgs/urls.py
git commit -m "feat: billing read endpoints (plans, subscription+entitlements, payments, invoices)"
```

---

## Task 14: billing API — checkout, verify, change, cancel

**Files:**
- Modify: `backend/api/v1/billing/{views,urls,serializers,exceptions}.py`, `backend/api/v1/billing/org_urls.py`
- Test: `backend/api/v1/billing/tests/test_write_endpoints.py`

**Interfaces:**
- Produces (all under `/orgs/<slug>/billing/`, `CsrfProtectedAPIView`, `billing.manage`, gateway injected via `get_payment_gateway()`):
  - `POST checkout/` `{plan_slug}` → creates subscription (`start_checkout`), calls `gateway.initialize_transaction` for `plan.amount` (or `BILLING_CARD_AUTH_AMOUNT` when trialing), returns `{authorization_url, reference}`; records a `pending` Payment.
  - `GET verify/?reference=` → `gateway.verify_transaction`; on success `save_authorization` + `record_payment(SUCCESS)` + `activate_from_charge` (or leave `trialing` for a trial auth) + `create_invoice`; idempotent.
  - `POST change/` `{plan_slug}` → `change_plan`; if a positive proration charge, `gateway.charge_authorization` on the default method then `record_payment`.
  - `POST cancel/` `{at_period_end: bool}` → `cancel`.

Because these tests exercise CSRF + cookie auth, use the auth-flow helpers (`register()`/`login()` from `api/v1/auth/tests/conftest.py`) rather than `force_authenticate`, and patch `get_payment_gateway` to return a `FakePaymentGateway`.

- [ ] **Step 1: Write the failing test** `test_write_endpoints.py`:

```python
import pytest
from unittest import mock
from rest_framework.test import APIClient
from domains.billing.models import Plan, Subscription

pytestmark = pytest.mark.django_db


@pytest.fixture
def plan():
    return Plan.objects.create(group="pro", slug="pro-m", name="Pro", interval=Plan.Interval.MONTHLY,
                               amount=500000, currency="NGN")


@pytest.fixture
def gateway():
    from domains.payments.tests.conftest import FakePaymentGateway
    fake = FakePaymentGateway()
    with mock.patch("api.v1.billing.views.get_payment_gateway", return_value=fake):
        yield fake


def test_checkout_returns_authorization_url(client_owner, org, plan, gateway):
    resp = client_owner.post(f"/api/v1/orgs/{org.slug}/billing/checkout/", {"plan_slug": "pro-m"}, format="json")
    assert resp.status_code == 200
    assert "authorization_url" in resp.json()
    assert Subscription.objects.filter(organization=org).exists()


def test_verify_activates(client_owner, org, plan, gateway):
    client_owner.post(f"/api/v1/orgs/{org.slug}/billing/checkout/", {"plan_slug": "pro-m"}, format="json")
    ref = ...  # pull the reference from the created pending Payment
    resp = client_owner.get(f"/api/v1/orgs/{org.slug}/billing/verify/?reference={ref}")
    assert resp.status_code == 200
    sub = Subscription.objects.get(organization=org)
    assert sub.status == Subscription.Status.ACTIVE
```
(`client_owner` is a cookie-authenticated APIClient built from the auth conftest helpers; define it in the billing tests conftest.)

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Implement** the four views, mapping domain errors → coded exceptions (`AlreadySubscribed → AlreadySubscribedError`, etc.). Inject the gateway at the view: `gateway = get_payment_gateway()`. Email dispatch (payment succeeded) uses `QueuedEmailSender()` by registered task name — enqueue after a successful verify.

- [ ] **Step 4: Run tests, expect PASS.**

- [ ] **Step 5: Commit.**
```bash
git add backend/api/v1/billing
git commit -m "feat: billing write endpoints (checkout, verify, change, cancel)"
```

---

## Task 15: Paystack webhook endpoint

**Files:**
- Create: `backend/api/v1/billing/webhook.py`
- Modify: `backend/api/v1/billing/urls.py`
- Test: `backend/api/v1/billing/tests/test_webhook.py`

**Interfaces:**
- Produces: `PaystackWebhookView(APIView)` — `permission_classes = [AllowAny]`, `authentication_classes = []`; reads `request.body` raw; verifies `X-Paystack-Signature` via `get_payment_gateway().verify_webhook_signature`; on invalid → 400 coded envelope; parses JSON; derives `event_id = str(payload["data"]["id"])`; `record_webhook_event` → if not created, return 200 (replay no-op); dispatches `charge.success`/failure to `payments` + `billing` (activate/renew or `charge_failed`), enqueues the transactional email; marks `processed_at`. Always returns 200 to Paystack on a handled event.

- [ ] **Step 1: Write the failing test** `test_webhook.py`:

```python
import hashlib, hmac, json
import pytest
from rest_framework.test import APIClient
from domains.billing.models import Plan, Subscription

pytestmark = pytest.mark.django_db
SECRET = "sek_test"


def _post(payload):
    body = json.dumps(payload).encode()
    sig = hmac.new(SECRET.encode(), body, hashlib.sha512).hexdigest()
    return APIClient().post("/api/v1/billing/webhook/paystack/", data=body,
                            content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE=sig)


@pytest.fixture(autouse=True)
def _secret(settings):
    settings.PAYSTACK_SECRET_KEY = SECRET
    settings.PAYMENT_GATEWAY_ADAPTER = "stub"


def test_bad_signature_rejected():
    body = json.dumps({"event": "charge.success", "data": {"id": 1}}).encode()
    resp = APIClient().post("/api/v1/billing/webhook/paystack/", data=body,
                            content_type="application/json", HTTP_X_PAYSTACK_SIGNATURE="deadbeef")
    assert resp.status_code == 400


def test_charge_success_activates_and_is_idempotent(org):
    plan = Plan.objects.create(group="pro", slug="pro-m", name="Pro", interval=Plan.Interval.MONTHLY,
                               amount=500000, currency="NGN")
    sub = Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.INCOMPLETE)
    payload = {"event": "charge.success", "data": {"id": 99, "reference": f"sub_{sub.id}_init",
               "amount": 500000, "status": "success", "authorization": {"authorization_code": "AUTH",
               "last4": "4242", "card_type": "visa", "exp_month": "12", "exp_year": "2030"},
               "customer": {"customer_code": "CUS"}, "metadata": {"subscription_id": sub.id}}}
    assert _post(payload).status_code == 200
    sub.refresh_from_db(); assert sub.status == Subscription.Status.ACTIVE
    # replay: still 200, no second payment
    assert _post(payload).status_code == 200
    from domains.payments.models import Payment
    assert Payment.objects.filter(provider_reference="sub_99").count() <= 1  # dedup by event id + reference
```

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Implement `webhook.py`.** Correlate the event to the subscription via `metadata.subscription_id` (set at checkout). Read raw body, verify, dedup, dispatch, respond 200. Use `get_payment_gateway()` for signature verification (the stub verifies against `PAYSTACK_SECRET_KEY`).

- [ ] **Step 4: Run tests, expect PASS.**

- [ ] **Step 5: Commit.**
```bash
git add backend/api/v1/billing/webhook.py backend/api/v1/billing/urls.py backend/api/v1/billing/tests/test_webhook.py
git commit -m "feat: signature-verified idempotent Paystack webhook endpoint"
```

---

## Task 16: Celery beat tasks + transactional emails

**Files:**
- Create: `backend/tasks/billing.py`
- Modify: `backend/config/celery.py` (beat schedule)
- Test: `backend/tasks/tests/test_billing_tasks.py`

**Interfaces:**
- Produces thin `@shared_task` wrappers (re-raise on failure, log, `autoretry_for`), each iterating the relevant `billing.services` queryset and composing `payments` + gateway:
  - `tasks.billing.renew_due_subscriptions` — for each due sub: finalize scheduled cancel, else charge default method → `renew_success` / `charge_failed`; enqueue email.
  - `tasks.billing.end_trials` — for each trial-ended sub: charge → `activate_from_charge` / `charge_failed`.
  - `tasks.billing.expire_past_due_subscriptions` — `expire` each grace-elapsed sub.
  - `tasks.billing.reconcile_pending_payments` — re-verify `pending` Payments older than N minutes via `gateway.verify_transaction`.
- Beat schedule entries keyed by task name (e.g. every 3600s for renew/expire/trials, 900s for reconcile).

- [ ] **Step 1: Write the failing test** `test_billing_tasks.py` — run tasks eagerly (`CELERY_TASK_ALWAYS_EAGER` is on under `test` settings) with the gateway patched to a `FakePaymentGateway`; assert state transitions. Example:

```python
import datetime as dt
from unittest import mock
import pytest
from domains.billing.models import Plan, Subscription
from domains.payments.models import PaymentMethod

pytestmark = pytest.mark.django_db


def test_renew_charges_and_extends(org, settings):
    settings.BILLING_GRACE_DAYS = 3
    plan = Plan.objects.create(group="pro", slug="pro-m", name="Pro", interval=Plan.Interval.MONTHLY,
                               amount=500000, currency="NGN")
    past = dt.datetime(2020, 1, 1, tzinfo=dt.UTC)
    Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.ACTIVE,
                                current_period_start=past, current_period_end=past)
    PaymentMethod.objects.create(organization=org, authorization_code="AUTH", last4="4242", is_default=True)
    from domains.payments.tests.conftest import FakePaymentGateway
    with mock.patch("tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=True)):
        from tasks.billing import renew_due_subscriptions
        renew_due_subscriptions()
    sub = Subscription.objects.get(organization=org)
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.current_period_end > past
```

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Implement `tasks/billing.py`** following `tasks/email.py`'s error-re-raise pattern; inject `get_payment_gateway()` and pass `timezone.now()` into the domain services (delivery layer supplies `now`). Add the beat schedule entries in `config/celery.py`.

- [ ] **Step 4: Run tests, expect PASS.** The discovery test (`tasks/tests/test_discovery.py`) auto-covers the new module — run it too.

- [ ] **Step 5: Commit.**
```bash
git add backend/tasks/billing.py backend/config/celery.py backend/tasks/tests/test_billing_tasks.py
git commit -m "feat: billing Celery tasks (renew, trials, expiry, reconcile) and beat schedule"
```

---

## Task 17: OpenAPI → TypeScript type generation pipeline

**Files:**
- Modify: `frontend/package.json` (devDep `openapi-typescript`, scripts)
- Create: `frontend/src/api/schema.d.ts` (generated), `scripts/gen-frontend-types.sh`, `scripts/gen-frontend-types.ps1`
- Modify: `scripts/test.sh`, `scripts/test.ps1` (regen + assert no drift), `frontend/tsconfig.json` (ensure `src/api/schema.d.ts` included)

**Interfaces:**
- Produces: `frontend/src/api/schema.d.ts` (`openapi-typescript` output) consumed by `frontend/src/api/billing.ts`. A `pnpm gen:types` script and a CI drift check.

- [ ] **Step 1: Add the tool.** In `frontend/`, add `"openapi-typescript"` to `devDependencies` (pin a current 7.x) and scripts: `"schema": "..."` is backend-side; add `"gen:types": "openapi-typescript ../backend/schema.json -o src/api/schema.d.ts"`. Install: `docker compose exec frontend pnpm install` (respecting `minimumReleaseAgeExclude` rules — only add an exclusion if genuinely blocked, per AGENTS.md).

- [ ] **Step 2: Write `scripts/gen-frontend-types.sh`:** generate the schema from the backend, then the TS types:
```bash
#!/usr/bin/env bash
set -euo pipefail
docker compose exec -T backend python manage.py spectacular --format openapi-json --file /app/schema.json
docker compose cp backend:/app/schema.json backend/schema.json
( cd frontend && pnpm gen:types )
```
Mirror in `scripts/gen-frontend-types.ps1`. Add `backend/schema.json` to `.gitignore` (build artifact), commit `frontend/src/api/schema.d.ts`.

- [ ] **Step 3: Generate + verify** the file exists and `docker compose exec frontend pnpm typecheck` passes.

- [ ] **Step 4: Add a drift check** to `scripts/test.sh` / `.ps1`: regenerate types and `git diff --exit-code frontend/src/api/schema.d.ts` (fail if the committed types are stale). Place it after the backend gate, before the frontend gate.

- [ ] **Step 5: Commit.**
```bash
git add frontend/package.json frontend/pnpm-lock.yaml frontend/src/api/schema.d.ts scripts/gen-frontend-types.sh scripts/gen-frontend-types.ps1 scripts/test.sh scripts/test.ps1 .gitignore
git commit -m "feat: generate frontend TS types from the backend OpenAPI schema"
```

---

## Task 18: React billing surface

**Files:**
- Create: `frontend/src/api/billing.ts`, `frontend/src/pages/billing/BillingPage.tsx` (+ `.test.tsx`), `frontend/src/pages/billing/CheckoutReturnPage.tsx`
- Modify: `frontend/src/App.tsx` (routes)

**Interfaces:**
- Produces: a `billing.ts` api module (using `schema.d.ts` types where practical, else thin interfaces mirroring the serializers) with `listPlans`, `getSubscription(slug)`, `checkout(slug, planSlug)`, `verify(slug, reference)`, `changePlan(slug, planSlug)`, `cancel(slug, atPeriodEnd)`, `listPayments(slug)`, `listInvoices(slug)`. A `BillingPage` under `/orgs/:slug/billing` (ProtectedRoute) and a `CheckoutReturnPage` under `/orgs/:slug/billing/return` that reads `?reference=` and calls `verify`.

- [ ] **Step 1: Write the failing component test** `BillingPage.test.tsx` — spy on `client.api` (the established pattern), render inside `MemoryRouter` + `AuthProvider`, assert the current plan and the plan grid render, and that clicking "Subscribe" calls the checkout path.

- [ ] **Step 2: Run it, expect FAIL.**

- [ ] **Step 3: Implement** `billing.ts` (import `{ api }` from `./client`), `BillingPage.tsx` (copy `MemberListPage.tsx`'s shape: `useParams`, `usePermission('billing.manage')`, fetch helper reused by mount effect + `refresh()`, `ApiError` handling, `role="alert"`, `data-testid`s), and `CheckoutReturnPage.tsx`. Redirect to Paystack via `window.location.href = authorization_url` on checkout. Add routes to `App.tsx` wrapped in `ProtectedRoute`.

- [ ] **Step 4: Run tests + typecheck, expect PASS.** `docker compose exec frontend pnpm test && docker compose exec frontend pnpm typecheck`.

- [ ] **Step 5: Commit.**
```bash
git add frontend/src/api/billing.ts frontend/src/pages/billing frontend/src/App.tsx
git commit -m "feat: React billing page, checkout return, and api module"
```

---

## Task 19: Astro pricing page

**Files:**
- Create: `website/src/pages/pricing.astro`
- Modify: `compose.yaml` (website `environment: INTERNAL_API_BASE_URL`), `.env.example` (note), `scripts/test.sh`/`.ps1` env allowlist already lists `INTERNAL_API_BASE_URL`

**Interfaces:**
- Produces: a public `/pricing` page rendering `GET /api/v1/billing/plans/` at build time, grouped by `group` with a monthly/annual toggle and a CTA to the app's registration/checkout.

- [ ] **Step 1: Add `INTERNAL_API_BASE_URL`** to the `website` service `environment:` in `compose.yaml` (default `http://backend:8000`), matching the existing `PUBLIC_*` entries. Confirm delivery: `docker compose exec -T website printenv | grep INTERNAL_API_BASE_URL`.

- [ ] **Step 2: Write `pricing.astro`** — frontmatter fetches plans (`const res = await fetch(`${import.meta.env.INTERNAL_API_BASE_URL}/api/v1/billing/plans/`)`), groups by `group`, renders cards; a client-side toggle switches monthly/annual amounts (format minor units → currency). Use the `Base` layout. Guard the fetch so a build without a running backend degrades gracefully (empty state), since `astro build` runs in the website container which depends on backend health.

- [ ] **Step 3: Verify** `docker compose exec website pnpm check && docker compose exec website pnpm build` pass.

- [ ] **Step 4: Commit.**
```bash
git add website/src/pages/pricing.astro compose.yaml .env.example
git commit -m "feat: Astro pricing page rendering plans from the API"
```

---

## Task 20: worker env guard + billing e2e + sprint docs

**Files:**
- Modify: `scripts/test.sh`, `scripts/test.ps1` (extend env guard to `celery-worker`/`celery-beat`)
- Create: `backend/domains/billing/management/commands/emit_paystack_webhook.py`, `frontend/e2e/billing.spec.ts`
- Modify: `sprint_status.md`, `sprint_history.md`

**Interfaces:**
- Produces: an env guard that also inspects the worker/beat containers; a management command that builds a correctly-signed webhook payload and prints the body + signature header (reading `PAYSTACK_SECRET_KEY` from the container env); a Playwright spec that drives checkout to redirect, then replays the signed webhook against the running stack and asserts activation.

- [ ] **Step 1: Extend the env-delivery guard.** In `scripts/test.sh`, after the backend loop, run the same derived-var loop against `docker compose exec -T celery-worker printenv` and `celery-beat printenv`, reporting any billing/Paystack var that failed to reach them. Mirror in `test.ps1`. (Delivery already works via `env_file`; this closes the Phase 2 verification gap the spec calls out.)

- [ ] **Step 2: Write `emit_paystack_webhook.py`** — a management command taking `--subscription <id> --event charge.success`, building the JSON payload, computing the HMAC-SHA512 signature with `settings.PAYSTACK_SECRET_KEY`, and printing `body` and `signature` (JSON) for the e2e to POST. Mirrors the `issue_verification_token` command the identity e2e uses.

- [ ] **Step 3: Write `billing.spec.ts`** (in `frontend/e2e/`, covered by the e2e Node tsconfig) — register+login a user (reuse identity helpers), seed a plan via `docker compose exec -T backend python manage.py` (add a small `seed_demo_plan` command or create via shell), hit checkout, then call `emit_paystack_webhook` via `execFileSync` and POST the signed body with `page.request.post` to `${API}/api/v1/billing/webhook/paystack/`, and assert the billing page shows an active subscription. No external network.

- [ ] **Step 4: Run the full gate.** `docker compose up -d && bash scripts/test.sh` (or `.ps1`) → `All checks passed.` including the new e2e.

- [ ] **Step 5: Cold-volume re-verification.** `docker compose down -v && docker compose up -d --build`, wait healthy, `bash scripts/test.sh`. This is the Phase 1/2 discipline — it surfaces migration ordering and env-delivery defects a warm DB hides.

- [ ] **Step 6: Update `sprint_status.md`** — mark Phase 3 complete, Phase 4 next, and record the verified acceptance checklist (mirror the Phase 2 "acceptance — verified from a clean volume" block, ticking each spec acceptance item). Append a `Phase 3 — Billing` entry to `sprint_history.md` using the required structure (scope, decisions, problems, deferred, tech debt, lessons, next steps).

- [ ] **Step 7: Commit.**
```bash
git add scripts/test.sh scripts/test.ps1 backend/domains/billing/management frontend/e2e/billing.spec.ts sprint_status.md sprint_history.md
git commit -m "test: worker env guard, billing webhook e2e, and Phase 3 sprint docs"
```

---

## Self-review

**Spec coverage** (each spec section → task):
- Plans + entitlement catalogue + per-plan values → Tasks 2, 3, 6.
- Subscription state machine (trials, activation, renewal, grace, expiry, cancel) → Tasks 4, 7, 8.
- Plan change with proration → Task 9.
- `PaymentGateway` boundary + Paystack adapter + signature → Tasks 10, 11, 12.
- Payment/invoice/webhook-event records + idempotency → Tasks 5, 10, 15.
- `billing.*` permissions + backfill → Task 1.
- API surface (plans, subscription, checkout, verify, change, cancel, payments, invoices, webhook) → Tasks 13, 14, 15.
- Background tasks + transactional emails → Task 16 (emails also dispatched in Tasks 14/15 at event points).
- OpenAPI-generated frontend types → Task 17.
- React billing surface → Task 18.
- Astro pricing page → Task 19.
- Config/env delivery (incl. worker guard) + cold-volume + sprint docs → Tasks 12, 19, 20.
- Amendment 1 (data migration) → Task 1. Amendment 2 (forbid `httpx`) → Task 11.

**Type consistency:** `resolve_entitlement`, `current_subscription`, `start_checkout`, `activate_from_charge`, `renew_success`, `charge_failed`, `expire`, `cancel`, `finalize_scheduled_cancellation`, `change_plan`, `proration_amount`, `period_end` are defined in `billing.services` (Tasks 6–9) and consumed by Tasks 14–16. `record_payment`, `save_authorization`, `default_payment_method`, `create_invoice`, `record_webhook_event`, and the `ports` dataclasses are defined in `payments` (Task 10) and consumed by Tasks 14–16. `get_payment_gateway` defined in Task 12, consumed in Tasks 14–16. `PaymentGateway`/`ChargeResult` names consistent throughout.

**Open decision surfaced during planning (flagged, not silently resolved):** Task 13 routes org-scoped billing under `/api/v1/orgs/<slug>/billing/...` to reuse `HasOrgPermission` + `get_organization` and get 404-not-403 for free, rather than the spec's flat `/billing/subscription/` sketch. The flat `/billing/plans/` (public) and `/billing/webhook/paystack/` remain flat. This is a delivery-URL refinement within the approved design; called out here for the reviewer.
