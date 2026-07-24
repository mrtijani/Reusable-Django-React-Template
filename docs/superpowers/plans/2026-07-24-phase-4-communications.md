# Phase 4 — Communications Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a reusable, event-driven notification system — in-app notifications, templated
email, category × channel user preferences, background delivery, and per-delivery tracking —
and retrofit the existing ad-hoc billing emails onto it.

**Architecture:** A new `domains/notifications/` domain owns the business rules: a code-declared
catalogue (channels, categories with per-channel defaults, events), an `emit` service that
resolves recipients × channels × preferences and writes `Notification` / `NotificationDelivery`
rows idempotently, and preference resolution. `emit` hands outbound deliveries to an **injected
`DeliveryQueue` port**, so the domain never imports Celery. The delivery layer supplies
`CeleryDeliveryQueue` (resolve-by-name, like `QueuedEmailSender`) and a
`tasks/notifications.py` delivery task that renders per-event HTML+text templates and sends via
the existing `EmailSender` boundary.

**Tech Stack:** Django 5.2 LTS, DRF + drf-spectacular, Celery (worker + beat), PostgreSQL,
Redis, pytest/pytest-django, React 19 + TypeScript 6 + vitest, Playwright.

## Global Constraints

Copied verbatim from `CLAUDE.md`, `AGENTS.md`, and the spec. **Every task's requirements
implicitly include this section.**

- **Business rules live in `domains/`.** Not in views, serializers, Celery tasks, React
  components, or middleware. Those layers orchestrate; they do not decide.
- **`domains/**` must not import** `api`, `tasks`, `integrations`, `rest_framework`,
  `rest_framework_simplejwt`, `jwt`, `celery`, `httpx`, `django.http`, `django.shortcuts`,
  `django.views`, `django.urls`, `django.template`, `django.core.mail`, or `smtplib`.
  `domains/**` **may** import plain `django` (e.g. `django.db`, `django.utils`,
  `django.conf.settings`).
- **Model FKs to the user use `settings.AUTH_USER_MODEL`**, never `domains.accounts.models.User`.
  Service-layer **type annotations** import the concrete `User` (django-stubs requires it).
- **Domain services take `now: dt.datetime` as a parameter** rather than reading the clock;
  the delivery layer supplies `timezone.now()`.
- **Celery task bodies are thin wrappers** that call into `domains/`. Task failures must be
  **recorded and observable — never swallowed** (log and re-raise so autoretry fires).
- **No environment-varying value is hardcoded.** Read from env, document in `.env.example`,
  and confirm it reaches the service that reads it.
- **Every change ships tests.** Business logic is tested through `domains/` with fakes, not
  through the API.
- **Conventional Commits** (`feat:`, `fix:`, `test:`, `chore:`, `docs:`, `refactor:`), frequent
  commits, each leaving the suite green. Branch is `feat/phase-4-communications` (already
  created; the spec commit is on it). No direct commits to `main`.
- **Version pins that must not be bumped:** Django `>=5.2,<5.3`; TypeScript `^6.0.2` in both
  `frontend/` and `website/`; `ruff==0.15.22`.
- **Adding a backend dependency is a two-step change** (edit `backend/pyproject.toml` + `uv lock`,
  then `docker compose build backend && docker compose up -d backend --force-recreate -V`).
  **This phase adds no new backend dependency** — if a task seems to need one, stop and flag it.
- **Only the `backend` service runs migrations** (`RUN_MIGRATIONS=true`). Never add that to
  `celery-worker` or `celery-beat`.
- Commands run from the repo root with the stack up (`docker compose up -d`). Backend commands
  run inside the container: `docker compose exec backend <cmd>`.

### Naming constants used across tasks (defined in Task 1, referenced everywhere after)

| Constant | Value |
|---|---|
| Channels | `in_app`, `email` |
| Categories | `billing`, `membership`, `system` |
| Events | `billing.payment_received`, `billing.payment_failed`, `billing.renewal_upcoming`, `billing.subscription_canceled`, `billing.subscription_expired`, `system.announcement` |
| Delivery task name | `tasks.notifications.deliver_notification` |
| Reminder task name | `tasks.notifications.send_renewal_reminders` |
| Email template path | `notifications/email/<event_type>.{html,txt}` |

---

## File Structure

**Created:**

| Path | Responsibility |
|---|---|
| `backend/domains/notifications/__init__.py` | package marker |
| `backend/domains/notifications/apps.py` | Django `AppConfig` |
| `backend/domains/notifications/catalogue.py` | leaf: channels, categories + defaults, events |
| `backend/domains/notifications/models.py` | `Notification`, `NotificationPreference`, `NotificationDelivery` |
| `backend/domains/notifications/ports.py` | `DeliveryQueue` protocol |
| `backend/domains/notifications/services.py` | `channel_enabled`, `preferences_matrix`, `set_preference`, `emit`, inbox reads/writes |
| `backend/domains/notifications/migrations/0001_initial.py` | schema |
| `backend/domains/notifications/tests/*` | domain tests + fixtures |
| `backend/domains/notifications/management/commands/emit_demo_notification.py` | DEBUG-only e2e trigger |
| `backend/integrations/notifications/{__init__,queue}.py` | `CeleryDeliveryQueue` |
| `backend/integrations/notifications/dispatch.py` | `dispatch_event`, `org_owner_user` — reachable from both `api/` and `tasks/` |
| `backend/tasks/notifications.py` | `deliver_notification`, `send_renewal_reminders` |
| `backend/templates/notifications/email/*.{html,txt}` | per-event email bodies + base layout |
| `backend/api/v1/notifications/{__init__,serializers,views,urls}.py` + `tests/` | HTTP surface |
| `frontend/src/api/notifications.ts` | typed client |
| `frontend/src/notifications/NotificationBell.tsx` (+ test) | bell UI |
| `frontend/src/pages/notifications/PreferencesPage.tsx` (+ test) | preferences UI |
| `frontend/e2e/notifications.spec.ts` | real-stack e2e |

**Modified:** `backend/config/settings/base.py` (INSTALLED_APPS, `TEMPLATES["DIRS"]`,
`NOTIFY_RENEWAL_LEAD_DAYS`), `backend/config/celery.py` (beat schedule),
`backend/domains/accounts/ports.py` + `backend/integrations/email/{smtp,console,queued}.py` +
`backend/tasks/email.py` (the `html` extension), `backend/tasks/billing.py` (retrofit),
`backend/api/v1/billing/webhook.py` + `views.py` (emit), `backend/api/v1/urls.py`,
`frontend/src/App.tsx`, `frontend/src/api/schema.d.ts` (regenerated), `.env.example`,
`scripts/test.sh` + `scripts/test.ps1` (frontend-only var exclusion), `sprint_status.md`,
`sprint_history.md`.

---

## Task 1: The notification catalogue

**Files:**
- Create: `backend/domains/notifications/__init__.py`
- Create: `backend/domains/notifications/apps.py`
- Create: `backend/domains/notifications/catalogue.py`
- Create: `backend/domains/notifications/tests/__init__.py`
- Test: `backend/domains/notifications/tests/test_catalogue.py`

**Interfaces:**
- Consumes: nothing (this is a leaf module, like `domains/access/catalogue.py`).
- Produces: `IN_APP`, `EMAIL`, `CHANNELS`; `BILLING`, `MEMBERSHIP`, `SYSTEM`, `CategorySpec`,
  `CATEGORIES`; the six event constants and `EVENTS`; `UnknownEvent`, `UnknownCategory`,
  `UnknownChannel`; `category_of(event_type) -> str`,
  `default_enabled(category, channel) -> bool`, `validate_channel(channel) -> None`,
  `label_of(category) -> str`.

- [ ] **Step 1: Write the failing test**

Create `backend/domains/notifications/tests/__init__.py` (empty file), then
`backend/domains/notifications/tests/test_catalogue.py`:

```python
"""The catalogue is the vocabulary. A typo here is a notification nobody receives."""

from __future__ import annotations

import pytest

from domains.notifications import catalogue


def test_every_event_maps_to_a_known_category() -> None:
    for event_type, category in catalogue.EVENTS.items():
        assert category in catalogue.CATEGORIES, f"{event_type} names an unknown category"


def test_every_category_declares_a_default_for_every_channel() -> None:
    for category, spec in catalogue.CATEGORIES.items():
        assert set(spec.defaults) == catalogue.CHANNELS, (
            f"{category} must declare a default for exactly the known channels"
        )


def test_category_of_returns_the_events_category() -> None:
    assert catalogue.category_of(catalogue.PAYMENT_FAILED) == catalogue.BILLING


def test_category_of_rejects_an_unknown_event() -> None:
    with pytest.raises(catalogue.UnknownEvent):
        catalogue.category_of("billing.nope")


def test_default_enabled_reads_the_category_spec() -> None:
    assert catalogue.default_enabled(catalogue.BILLING, catalogue.EMAIL) is True
    # System announcements are in-app by default; a user opts INTO emailed ones.
    assert catalogue.default_enabled(catalogue.SYSTEM, catalogue.EMAIL) is False
    assert catalogue.default_enabled(catalogue.SYSTEM, catalogue.IN_APP) is True


def test_default_enabled_rejects_unknown_category_and_channel() -> None:
    with pytest.raises(catalogue.UnknownCategory):
        catalogue.default_enabled("nope", catalogue.EMAIL)
    with pytest.raises(catalogue.UnknownChannel):
        catalogue.default_enabled(catalogue.BILLING, "carrier-pigeon")


def test_validate_channel_accepts_known_and_rejects_unknown() -> None:
    catalogue.validate_channel(catalogue.IN_APP)
    with pytest.raises(catalogue.UnknownChannel):
        catalogue.validate_channel("smoke-signal")


def test_the_catalogue_is_immutable_at_runtime() -> None:
    with pytest.raises(TypeError):
        catalogue.EVENTS["billing.sneaky"] = catalogue.BILLING  # type: ignore[index]
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest domains/notifications/tests/test_catalogue.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'domains.notifications'`

- [ ] **Step 3: Create the package and the app config**

`backend/domains/notifications/__init__.py` — empty file.

`backend/domains/notifications/apps.py`:

```python
from django.apps import AppConfig


class NotificationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "domains.notifications"
    label = "notifications"
```

- [ ] **Step 4: Write the catalogue**

`backend/domains/notifications/catalogue.py`:

```python
"""The notification vocabulary: channels, categories, and events.

Declared in code for the same reason domains/access/catalogue.py is: an event
nothing can deliver is not an event, it is a typo that notifies nobody, forever,
silently. category_of() converts that silent failure into a call-time error.

Per-channel DEFAULTS live on the CATEGORY, not the event, because the preference
matrix a user edits is category x channel. An event-level default would have
nothing to fall back to when channel_enabled() is asked about a category the user
has never touched. See the spec's Amendment 1.

This module imports nothing from domains/ — it is a leaf, so models, services,
and the API layer can all depend on it without a cycle.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import MappingProxyType
from typing import Final, NamedTuple


class UnknownEvent(Exception):
    """An event type that is not in the catalogue."""


class UnknownCategory(Exception):
    """A category that is not in the catalogue."""


class UnknownChannel(Exception):
    """A channel that is not in the catalogue."""


# --- channels ---------------------------------------------------------------
IN_APP: Final = "in_app"
EMAIL: Final = "email"

CHANNELS: Final[frozenset[str]] = frozenset({IN_APP, EMAIL})


# --- categories -------------------------------------------------------------
class CategorySpec(NamedTuple):
    """A preference group: what a user sees one row of toggles for."""

    label: str
    defaults: Mapping[str, bool]


BILLING: Final = "billing"
MEMBERSHIP: Final = "membership"
SYSTEM: Final = "system"

# MappingProxyType, not a plain dict: the catalogue is a compile-time constant,
# and a module-level dict is one stray line away from being mutated at runtime.
CATEGORIES: Final[Mapping[str, CategorySpec]] = MappingProxyType(
    {
        BILLING: CategorySpec(
            label="Billing and subscription",
            defaults=MappingProxyType({IN_APP: True, EMAIL: True}),
        ),
        MEMBERSHIP: CategorySpec(
            label="Organization membership",
            defaults=MappingProxyType({IN_APP: True, EMAIL: True}),
        ),
        SYSTEM: CategorySpec(
            label="System announcements",
            # Deliberately not emailed by default: a product that broadcasts
            # announcements should not mail every user on day one. Opt-in.
            defaults=MappingProxyType({IN_APP: True, EMAIL: False}),
        ),
    }
)


# --- events -----------------------------------------------------------------
PAYMENT_RECEIVED: Final = "billing.payment_received"
PAYMENT_FAILED: Final = "billing.payment_failed"
RENEWAL_UPCOMING: Final = "billing.renewal_upcoming"
SUBSCRIPTION_CANCELED: Final = "billing.subscription_canceled"
SUBSCRIPTION_EXPIRED: Final = "billing.subscription_expired"
SYSTEM_ANNOUNCEMENT: Final = "system.announcement"

# event type -> category. An event attempts EVERY channel; the category's
# preference decides which ones actually fire.
EVENTS: Final[Mapping[str, str]] = MappingProxyType(
    {
        PAYMENT_RECEIVED: BILLING,
        PAYMENT_FAILED: BILLING,
        RENEWAL_UPCOMING: BILLING,
        SUBSCRIPTION_CANCELED: BILLING,
        SUBSCRIPTION_EXPIRED: BILLING,
        SYSTEM_ANNOUNCEMENT: SYSTEM,
    }
)


def category_of(event_type: str) -> str:
    """Return the event's category, raising UnknownEvent if it is not declared."""
    try:
        return EVENTS[event_type]
    except KeyError as exc:
        raise UnknownEvent(event_type) from exc


def validate_channel(channel: str) -> None:
    """Raise UnknownChannel unless the string is a known channel."""
    if channel not in CHANNELS:
        raise UnknownChannel(channel)


def validate_category(category: str) -> None:
    """Raise UnknownCategory unless the string is a known category."""
    if category not in CATEGORIES:
        raise UnknownCategory(category)


def label_of(category: str) -> str:
    """The human label for a category, for the preferences UI."""
    validate_category(category)
    return CATEGORIES[category].label


def default_enabled(category: str, channel: str) -> bool:
    """Whether this channel is on by default for this category.

    This is the fallback channel_enabled() uses when the user has no stored
    preference row — which is the normal case, since rows are written only on
    an explicit override.
    """
    validate_category(category)
    validate_channel(channel)
    return CATEGORIES[category].defaults[channel]
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `docker compose exec backend pytest domains/notifications/tests/test_catalogue.py -v`
Expected: PASS — 8 passed

- [ ] **Step 6: Commit**

```bash
git add backend/domains/notifications/
git commit -m "feat: add the notification catalogue (channels, categories, events)"
```

---

## Task 2: Models and migration

**Files:**
- Create: `backend/domains/notifications/models.py`
- Create: `backend/domains/notifications/migrations/__init__.py`
- Create: `backend/domains/notifications/migrations/0001_initial.py` (generated)
- Modify: `backend/config/settings/base.py` (INSTALLED_APPS)
- Test: `backend/domains/notifications/tests/test_models.py`
- Test: `backend/domains/notifications/tests/conftest.py`

**Interfaces:**
- Consumes: Task 1's `catalogue` constants (for test data only — models do not import it).
- Produces: `Notification`, `NotificationPreference`, `NotificationDelivery` (with
  `NotificationDelivery.Status.PENDING|SENT|FAILED`). Fixtures `owner`, `org`, `member`.

- [ ] **Step 1: Write the failing test**

`backend/domains/notifications/tests/conftest.py`:

```python
"""Fixtures shared by the notifications domain tests.

Reuses the org/owner fixtures from the organizations tests rather than
redefining organization-creation logic here: one owner, one org fixture,
no drift — the same reasoning as domains/billing/tests/conftest.py.
"""

from __future__ import annotations

import pytest

from domains.accounts.models import User
from domains.organizations.tests.conftest import org, owner

__all__ = ["member", "org", "owner"]


@pytest.fixture
def member() -> User:
    """A second user, for asserting that fan-out and scoping are per-recipient."""
    return User.objects.create_user(email="member@example.com", password="pw-12345")
```

`backend/domains/notifications/tests/test_models.py`:

```python
from __future__ import annotations

import pytest
from django.db import IntegrityError

from domains.accounts.models import User
from domains.notifications import catalogue
from domains.notifications.models import (
    Notification,
    NotificationDelivery,
    NotificationPreference,
)
from domains.organizations.models import Organization

pytestmark = pytest.mark.django_db


def test_a_notification_starts_unread(owner: User, org: Organization) -> None:
    notification = Notification.objects.create(
        recipient=owner,
        organization=org,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        title="Payment failed",
        body="We could not renew Pro.",
        dedup_key="billing.payment_failed:1:sub-1",
    )
    assert notification.read_at is None


def test_organization_is_optional(owner: User) -> None:
    """Account-level events have no org; they must not need a placeholder one."""
    notification = Notification.objects.create(
        recipient=owner,
        category=catalogue.SYSTEM,
        event_type=catalogue.SYSTEM_ANNOUNCEMENT,
        title="Scheduled maintenance",
        dedup_key="system.announcement:1:maint-1",
    )
    assert notification.organization is None


def test_notification_dedup_key_is_unique(owner: User) -> None:
    Notification.objects.create(
        recipient=owner,
        category=catalogue.SYSTEM,
        event_type=catalogue.SYSTEM_ANNOUNCEMENT,
        title="One",
        dedup_key="duplicate-key",
    )
    with pytest.raises(IntegrityError):
        Notification.objects.create(
            recipient=owner,
            category=catalogue.SYSTEM,
            event_type=catalogue.SYSTEM_ANNOUNCEMENT,
            title="Two",
            dedup_key="duplicate-key",
        )


def test_one_preference_row_per_recipient_category_channel(owner: User) -> None:
    NotificationPreference.objects.create(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    with pytest.raises(IntegrityError):
        NotificationPreference.objects.create(
            recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=True
        )


def test_a_delivery_starts_pending_with_no_attempts(owner: User) -> None:
    delivery = NotificationDelivery.objects.create(
        recipient=owner,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        channel=catalogue.EMAIL,
        subject="Payment failed",
        dedup_key="billing.payment_failed:1:email:sub-1",
    )
    assert delivery.status == NotificationDelivery.Status.PENDING
    assert delivery.attempts == 0
    assert delivery.sent_at is None


def test_delivery_dedup_key_is_unique(owner: User) -> None:
    NotificationDelivery.objects.create(
        recipient=owner,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        channel=catalogue.EMAIL,
        subject="One",
        dedup_key="same-delivery-key",
    )
    with pytest.raises(IntegrityError):
        NotificationDelivery.objects.create(
            recipient=owner,
            category=catalogue.BILLING,
            event_type=catalogue.PAYMENT_FAILED,
            channel=catalogue.EMAIL,
            subject="Two",
            dedup_key="same-delivery-key",
        )
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest domains/notifications/tests/test_models.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'domains.notifications.models'`

- [ ] **Step 3: Write the models**

`backend/domains/notifications/models.py`:

```python
"""Notification records: the in-app inbox, user preferences, and delivery tracking.

This module imports django.db, django.conf and django.utils only. It must not
import django.http, django.shortcuts, django.views, django.urls, django.template,
rest_framework, api, tasks, or integrations. See backend/tests/test_architecture.py.

`category` and `channel` are plain CharFields rather than TextChoices, and are
validated against domains/notifications/catalogue.py in services — exactly as
PlanEntitlement.key is. Baking the vocabulary into `choices` would mean a product
adding a category has to ship a migration for what is a code-level constant.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone

from domains.organizations.models import Organization  # domain->domain import, allowed


class Notification(models.Model):
    """One in-app inbox item for one recipient.

    Created only when the in-app channel is enabled for the recipient's category
    preference — the row's existence IS the in-app delivery record, which is why
    there is no channel="in_app" NotificationDelivery alongside it.
    """

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    # Context, not ownership: billing/membership events set it, account-level
    # events leave it null. The bell shows a user's notifications across orgs.
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    category = models.CharField(max_length=50)
    event_type = models.CharField(max_length=100)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    # Unique: this is what makes a re-emitted event (task retry, redelivery,
    # overlapping beat run) a no-op rather than a duplicate in someone's bell.
    dedup_key = models.CharField(max_length=255, unique=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "-created_at"], name="notif_recipient_recent_idx"),
            models.Index(fields=["recipient", "read_at"], name="notif_recipient_read_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.recipient_id}:{self.event_type}"


class NotificationPreference(models.Model):
    """One recipient's override for one category on one channel.

    Rows exist ONLY where a user has overridden a default, so a new user needs no
    backfill: an absent row means "use the catalogue default".
    """

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )
    category = models.CharField(max_length=50)
    channel = models.CharField(max_length=20)
    enabled = models.BooleanField()

    class Meta:
        ordering = ["category", "channel"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "category", "channel"],
                name="uniq_notification_preference",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.recipient_id}:{self.category}:{self.channel}={self.enabled}"


class NotificationDelivery(models.Model):
    """A tracked attempt to deliver one event to one recipient on one OUTBOUND channel.

    Outbound only (email today; SMS/push are where this extends). In-app needs no
    row here because the Notification itself is the record.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_deliveries",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notification_deliveries",
    )
    category = models.CharField(max_length=50)
    event_type = models.CharField(max_length=100)
    channel = models.CharField(max_length=20)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    # The emitter's in-app title doubles as the email subject, so one string
    # serves both surfaces and only the BODY is templated.
    subject = models.CharField(max_length=255, blank=True)
    # Everything the template needs, captured at emit time so the delivery is
    # self-contained and re-renderable on a retry days later.
    context = models.JSONField(default=dict, blank=True)
    dedup_key = models.CharField(max_length=255, unique=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"], name="notif_delivery_status_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.recipient_id}:{self.event_type}:{self.channel}:{self.status}"
```

- [ ] **Step 4: Register the app**

Modify `backend/config/settings/base.py` — add `"domains.notifications",` to the end of
`INSTALLED_APPS` (after `"domains.payments",`):

```python
    "domains.accounts",
    "domains.organizations",
    "domains.billing",
    "domains.payments",
    "domains.notifications",
]
```

- [ ] **Step 5: Generate the migration**

Create `backend/domains/notifications/migrations/__init__.py` (empty file), then run:

```bash
docker compose exec backend python manage.py makemigrations notifications
```

Expected output: `Migrations for 'notifications': domains/notifications/migrations/0001_initial.py`
listing `CreateModel` for `Notification`, `NotificationPreference`, `NotificationDelivery`.

- [ ] **Step 6: Apply the migration**

Run: `docker compose exec backend python manage.py migrate notifications`
Expected: `Applying notifications.0001_initial... OK`

- [ ] **Step 7: Run tests to verify they pass**

Run: `docker compose exec backend pytest domains/notifications/tests/ -v`
Expected: PASS — all catalogue + model tests green (14 passed)

- [ ] **Step 8: Commit**

```bash
git add backend/domains/notifications/ backend/config/settings/base.py
git commit -m "feat: add notification, preference, and delivery models"
```

---

## Task 3: Preference resolution

**Files:**
- Create: `backend/domains/notifications/services.py`
- Test: `backend/domains/notifications/tests/test_preferences.py`

**Interfaces:**
- Consumes: Task 1 `catalogue`, Task 2 `NotificationPreference`.
- Produces:
  - `channel_enabled(*, recipient: User, category: str, channel: str) -> bool`
  - `preferences_matrix(*, recipient: User) -> list[dict[str, Any]]` — one entry per category:
    `{"category": str, "label": str, "channels": {"in_app": bool, "email": bool}}`, ordered by
    category name.
  - `set_preference(*, recipient: User, category: str, channel: str, enabled: bool) -> None`

- [ ] **Step 1: Write the failing test**

`backend/domains/notifications/tests/test_preferences.py`:

```python
from __future__ import annotations

import pytest

from domains.accounts.models import User
from domains.notifications import catalogue, services
from domains.notifications.models import NotificationPreference

pytestmark = pytest.mark.django_db


def test_absent_row_falls_back_to_the_catalogue_default(owner: User) -> None:
    assert NotificationPreference.objects.count() == 0
    assert services.channel_enabled(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL
    ) is True
    assert services.channel_enabled(
        recipient=owner, category=catalogue.SYSTEM, channel=catalogue.EMAIL
    ) is False


def test_a_stored_override_beats_the_default(owner: User) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    assert services.channel_enabled(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL
    ) is False


def test_a_preference_is_scoped_to_its_recipient(owner: User, member: User) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    assert services.channel_enabled(
        recipient=member, category=catalogue.BILLING, channel=catalogue.EMAIL
    ) is True, "one user's opt-out must not mute another user"


def test_set_preference_is_an_upsert_not_a_duplicate(owner: User) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=True
    )
    assert NotificationPreference.objects.filter(recipient=owner).count() == 1
    assert services.channel_enabled(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL
    ) is True


def test_set_preference_rejects_unknown_category_or_channel(owner: User) -> None:
    with pytest.raises(catalogue.UnknownCategory):
        services.set_preference(
            recipient=owner, category="nope", channel=catalogue.EMAIL, enabled=True
        )
    with pytest.raises(catalogue.UnknownChannel):
        services.set_preference(
            recipient=owner, category=catalogue.BILLING, channel="nope", enabled=True
        )


def test_matrix_returns_every_category_and_channel_with_defaults_merged(owner: User) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    matrix = services.preferences_matrix(recipient=owner)

    assert {entry["category"] for entry in matrix} == set(catalogue.CATEGORIES)
    by_category = {entry["category"]: entry for entry in matrix}
    # The override shows through...
    assert by_category[catalogue.BILLING]["channels"][catalogue.EMAIL] is False
    # ...and every untouched cell still carries its default, so the UI always
    # renders a full grid without knowing the defaults itself.
    assert by_category[catalogue.BILLING]["channels"][catalogue.IN_APP] is True
    assert by_category[catalogue.SYSTEM]["channels"][catalogue.EMAIL] is False
    assert by_category[catalogue.BILLING]["label"] == "Billing and subscription"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest domains/notifications/tests/test_preferences.py -v`
Expected: FAIL — `ImportError: cannot import name 'services'`

- [ ] **Step 3: Write the preference services**

`backend/domains/notifications/services.py`:

```python
"""Notification business rules: who is notified, on which channels, and once only.

This module decides. The delivery layer (tasks/, integrations/) renders and
sends; it makes no decision about whether a message should exist.

It imports django.db and django.utils only — never celery, never django.template,
never integrations. Outbound delivery leaves this module through the DeliveryQueue
port in ports.py, which the delivery layer implements.
"""

from __future__ import annotations

from typing import Any

from domains.accounts.models import User

from . import catalogue
from .models import NotificationPreference


def channel_enabled(*, recipient: User, category: str, channel: str) -> bool:
    """Whether this recipient wants this category on this channel.

    A stored row is an explicit override and wins. Its absence is the normal
    case — rows are written only when a user changes something — so the
    catalogue default is the answer for almost every lookup.
    """
    catalogue.validate_category(category)
    catalogue.validate_channel(channel)

    preference = NotificationPreference.objects.filter(
        recipient=recipient, category=category, channel=channel
    ).first()
    if preference is not None:
        return preference.enabled
    return catalogue.default_enabled(category, channel)


def set_preference(*, recipient: User, category: str, channel: str, enabled: bool) -> None:
    """Upsert one cell of the recipient's category x channel matrix."""
    catalogue.validate_category(category)
    catalogue.validate_channel(channel)

    NotificationPreference.objects.update_or_create(
        recipient=recipient,
        category=category,
        channel=channel,
        defaults={"enabled": enabled},
    )


def preferences_matrix(*, recipient: User) -> list[dict[str, Any]]:
    """The full grid, defaults merged with overrides.

    Returned complete rather than sparse so the UI renders every toggle without
    having to know the catalogue's defaults — the API is the single place the
    default/override merge happens.
    """
    stored = {
        (preference.category, preference.channel): preference.enabled
        for preference in NotificationPreference.objects.filter(recipient=recipient)
    }

    return [
        {
            "category": category,
            "label": spec.label,
            "channels": {
                channel: stored.get((category, channel), spec.defaults[channel])
                for channel in sorted(catalogue.CHANNELS)
            },
        }
        for category, spec in sorted(catalogue.CATEGORIES.items())
    ]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `docker compose exec backend pytest domains/notifications/tests/test_preferences.py -v`
Expected: PASS — 6 passed

- [ ] **Step 5: Commit**

```bash
git add backend/domains/notifications/services.py backend/domains/notifications/tests/test_preferences.py
git commit -m "feat: resolve notification preferences from stored overrides and catalogue defaults"
```

---

## Task 4: The emit service and the DeliveryQueue port

This is the heart of the phase. It must be idempotent and must not enqueue before commit.

**Files:**
- Create: `backend/domains/notifications/ports.py`
- Modify: `backend/domains/notifications/services.py` (append `emit` + key helpers)
- Test: `backend/domains/notifications/tests/test_emit.py`

**Interfaces:**
- Consumes: Task 1 `catalogue`, Task 2 models, Task 3 `channel_enabled`.
- Produces:
  - `ports.DeliveryQueue` — Protocol with `enqueue(self, *, delivery_id: int) -> None`
  - `services.emit(*, event_type: str, recipients: Sequence[User], title: str, key: str,
    queue: DeliveryQueue, now: dt.datetime, body: str = "", data: dict[str, Any] | None = None,
    organization: Organization | None = None) -> None`

- [ ] **Step 1: Write the failing test**

`backend/domains/notifications/tests/test_emit.py`:

```python
"""emit() is the fan-out. Its two hard requirements are idempotency and
not enqueuing work before the rows it refers to are visible."""

from __future__ import annotations

import datetime as dt

import pytest

from domains.accounts.models import User
from domains.notifications import catalogue, services
from domains.notifications.models import Notification, NotificationDelivery
from domains.organizations.models import Organization

pytestmark = pytest.mark.django_db

NOW = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


class FakeQueue:
    """Records what would have been enqueued. No Celery in domain tests."""

    def __init__(self) -> None:
        self.enqueued: list[int] = []

    def enqueue(self, *, delivery_id: int) -> None:
        self.enqueued.append(delivery_id)


def emit_payment_failed(recipient: User, org: Organization, queue: FakeQueue, key: str) -> None:
    services.emit(
        event_type=catalogue.PAYMENT_FAILED,
        recipients=[recipient],
        title="Payment failed",
        body="We could not renew Pro.",
        data={"plan": "pro"},
        organization=org,
        key=key,
        queue=queue,
        now=NOW,
    )


def test_emit_creates_an_inbox_item_and_a_pending_email_delivery(
    django_capture_on_commit_callbacks, owner: User, org: Organization
) -> None:
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    notification = Notification.objects.get(recipient=owner)
    assert notification.title == "Payment failed"
    assert notification.category == catalogue.BILLING
    assert notification.organization == org
    assert notification.data == {"plan": "pro"}
    assert notification.read_at is None

    delivery = NotificationDelivery.objects.get(recipient=owner)
    assert delivery.channel == catalogue.EMAIL
    assert delivery.status == NotificationDelivery.Status.PENDING
    assert delivery.subject == "Payment failed", "the in-app title doubles as the subject"
    assert queue.enqueued == [delivery.pk]


def test_emit_is_idempotent_on_the_same_key(
    django_capture_on_commit_callbacks, owner: User, org: Organization
) -> None:
    """A retried task, a redelivered webhook, an overlapping beat run — all of
    these re-emit the same event, and none may duplicate it."""
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")
    first_enqueued = list(queue.enqueued)

    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    assert Notification.objects.count() == 1
    assert NotificationDelivery.objects.count() == 1
    assert queue.enqueued == first_enqueued, "a duplicate emit must not re-enqueue delivery"


def test_a_different_key_is_a_different_notification(
    django_capture_on_commit_callbacks, owner: User, org: Organization
) -> None:
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")
        emit_payment_failed(owner, org, queue, key="sub-2")

    assert Notification.objects.count() == 2


def test_the_in_app_channel_can_be_muted_without_muting_email(
    django_capture_on_commit_callbacks, owner: User, org: Organization
) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.IN_APP, enabled=False
    )
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    assert Notification.objects.count() == 0
    assert NotificationDelivery.objects.count() == 1


def test_the_email_channel_can_be_muted_without_muting_in_app(
    django_capture_on_commit_callbacks, owner: User, org: Organization
) -> None:
    services.set_preference(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    assert Notification.objects.count() == 1
    assert NotificationDelivery.objects.count() == 0
    assert queue.enqueued == [], "nothing to deliver means nothing to enqueue"


def test_fan_out_reaches_every_recipient_independently(
    django_capture_on_commit_callbacks, owner: User, member: User, org: Organization
) -> None:
    services.set_preference(
        recipient=member, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        services.emit(
            event_type=catalogue.PAYMENT_FAILED,
            recipients=[owner, member],
            title="Payment failed",
            organization=org,
            key="sub-1",
            queue=queue,
            now=NOW,
        )

    assert Notification.objects.count() == 2, "both get the in-app item"
    assert NotificationDelivery.objects.count() == 1, "only owner still wants the email"
    assert NotificationDelivery.objects.get().recipient == owner


def test_emit_rejects_an_event_that_is_not_in_the_catalogue(owner: User) -> None:
    with pytest.raises(catalogue.UnknownEvent):
        services.emit(
            event_type="billing.not_declared",
            recipients=[owner],
            title="Nope",
            key="k",
            queue=FakeQueue(),
            now=NOW,
        )


def test_delivery_carries_the_render_context(
    django_capture_on_commit_callbacks, owner: User, org: Organization
) -> None:
    """The template renders from this days later on a retry, so everything it
    needs must be captured at emit time, not looked up at send time."""
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True):
        emit_payment_failed(owner, org, queue, key="sub-1")

    context = NotificationDelivery.objects.get().context
    assert context["title"] == "Payment failed"
    assert context["body"] == "We could not renew Pro."
    assert context["data"] == {"plan": "pro"}
    assert context["organization_name"] == org.name


def test_nothing_is_enqueued_before_the_transaction_commits(
    django_capture_on_commit_callbacks, owner: User, org: Organization
) -> None:
    """Enqueuing inside the transaction races the worker: it can look up a row
    the committing transaction has not made visible yet. on_commit is the fix."""
    queue = FakeQueue()
    with django_capture_on_commit_callbacks(execute=True) as callbacks:
        emit_payment_failed(owner, org, queue, key="sub-1")
        assert queue.enqueued == [], "enqueue must be deferred to on_commit"

    assert len(callbacks) == 1
    assert len(queue.enqueued) == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest domains/notifications/tests/test_emit.py -v`
Expected: FAIL — `AttributeError: module 'domains.notifications.services' has no attribute 'emit'`

- [ ] **Step 3: Write the port**

`backend/domains/notifications/ports.py`:

```python
"""Interfaces the notifications domain requires of the outside world.

The domain declares these; integrations/ implements them. That direction is what
lets emit() schedule background delivery without importing celery — which the
layering contract forbids and backend/tests/test_architecture.py enforces.
"""

from __future__ import annotations

from typing import Protocol


class DeliveryQueue(Protocol):
    """Schedules one outbound delivery for background processing.

    Implementations live in integrations/notifications/.
    """

    def enqueue(self, *, delivery_id: int) -> None: ...
```

- [ ] **Step 4: Append emit to the services module**

Add these imports to the top of `backend/domains/notifications/services.py` (merging with the
existing `from __future__`/typing imports):

```python
import datetime as dt
from collections.abc import Sequence
from functools import partial
from typing import Any

from django.db import transaction

from domains.accounts.models import User
from domains.organizations.models import Organization

from . import catalogue
from .models import Notification, NotificationDelivery, NotificationPreference
from .ports import DeliveryQueue
```

Then append to the end of the file:

```python
def _notification_key(*, event_type: str, recipient: User, key: str) -> str:
    return f"{event_type}:{recipient.pk}:{key}"


def _delivery_key(*, event_type: str, recipient: User, channel: str, key: str) -> str:
    return f"{event_type}:{recipient.pk}:{channel}:{key}"


def _enqueue_all(queue: DeliveryQueue, delivery_ids: list[int]) -> None:
    for delivery_id in delivery_ids:
        queue.enqueue(delivery_id=delivery_id)


def emit(
    *,
    event_type: str,
    recipients: Sequence[User],
    title: str,
    key: str,
    queue: DeliveryQueue,
    now: dt.datetime,
    body: str = "",
    data: dict[str, Any] | None = None,
    organization: Organization | None = None,
) -> None:
    """Fan one event out to its recipients across every enabled channel.

    `key` is the caller's stable identifier for THIS occurrence — a subscription
    id plus the period being renewed, a payment reference, an announcement slug.
    It must be the same string on a retry and different for a genuinely new
    occurrence, because it is what makes this call idempotent: re-emitting
    creates no second inbox item and re-enqueues no second email.

    Recipients are passed in, not resolved here: the caller has the org context
    (which member is the owner, who holds billing.manage) and resolving it here
    would couple the notification core to every other domain's models.
    """
    category = catalogue.category_of(event_type)
    payload = dict(data or {})
    context = {
        "title": title,
        "body": body,
        "data": payload,
        "organization_name": organization.name if organization is not None else "",
    }

    queued: list[int] = []

    with transaction.atomic():
        for recipient in recipients:
            if channel_enabled(recipient=recipient, category=category, channel=catalogue.IN_APP):
                Notification.objects.get_or_create(
                    dedup_key=_notification_key(
                        event_type=event_type, recipient=recipient, key=key
                    ),
                    defaults={
                        "recipient": recipient,
                        "organization": organization,
                        "category": category,
                        "event_type": event_type,
                        "title": title,
                        "body": body,
                        "data": payload,
                        "created_at": now,
                    },
                )

            if channel_enabled(recipient=recipient, category=category, channel=catalogue.EMAIL):
                delivery, created = NotificationDelivery.objects.get_or_create(
                    dedup_key=_delivery_key(
                        event_type=event_type,
                        recipient=recipient,
                        channel=catalogue.EMAIL,
                        key=key,
                    ),
                    defaults={
                        "recipient": recipient,
                        "organization": organization,
                        "category": category,
                        "event_type": event_type,
                        "channel": catalogue.EMAIL,
                        "status": NotificationDelivery.Status.PENDING,
                        "subject": title,
                        "context": context,
                        "created_at": now,
                    },
                )
                # Only a NEWLY created delivery is scheduled. An existing row is
                # either already queued or already sent; re-enqueuing it would
                # be the duplicate this whole key scheme exists to prevent.
                if created:
                    queued.append(delivery.pk)

        # Deferred to commit, NOT called here: a worker that picks the task up
        # while this transaction is still open queries for a row it cannot see
        # yet and reports a delivery that "does not exist". See spec Amendment 2.
        if queued:
            transaction.on_commit(partial(_enqueue_all, queue, queued))
```

- [ ] **Step 5: Run tests to verify they pass**

Run: `docker compose exec backend pytest domains/notifications/tests/test_emit.py -v`
Expected: PASS — 9 passed

- [ ] **Step 6: Run the whole domain suite and the type checker**

Run: `docker compose exec backend pytest domains/notifications/ -v && docker compose exec backend mypy .`
Expected: all tests PASS; mypy `Success: no issues found`

- [ ] **Step 7: Commit**

```bash
git add backend/domains/notifications/
git commit -m "feat: add idempotent notification emit with an injected delivery queue port"
```

---

## Task 5: Inbox reads and writes

**Files:**
- Modify: `backend/domains/notifications/services.py` (append)
- Test: `backend/domains/notifications/tests/test_inbox.py`

**Interfaces:**
- Consumes: Task 2 `Notification`.
- Produces:
  - `list_notifications(*, recipient: User, unread_only: bool = False) -> QuerySet[Notification]`
  - `unread_count(*, recipient: User) -> int`
  - `mark_read(*, recipient: User, notification_id: int, now: dt.datetime) -> Notification | None`
    (returns `None` when the id is not the recipient's — the API turns that into a 404)
  - `mark_all_read(*, recipient: User, now: dt.datetime) -> int` (number updated)

- [ ] **Step 1: Write the failing test**

`backend/domains/notifications/tests/test_inbox.py`:

```python
from __future__ import annotations

import datetime as dt

import pytest

from domains.accounts.models import User
from domains.notifications import catalogue, services
from domains.notifications.models import Notification

pytestmark = pytest.mark.django_db

NOW = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


def make(recipient: User, key: str, *, read: bool = False) -> Notification:
    return Notification.objects.create(
        recipient=recipient,
        category=catalogue.SYSTEM,
        event_type=catalogue.SYSTEM_ANNOUNCEMENT,
        title=f"Announcement {key}",
        dedup_key=f"system.announcement:{recipient.pk}:{key}",
        read_at=NOW if read else None,
    )


def test_list_is_scoped_to_the_recipient(owner: User, member: User) -> None:
    make(owner, "a")
    make(member, "b")
    assert [n.recipient for n in services.list_notifications(recipient=owner)] == [owner]


def test_unread_only_filters_out_read_items(owner: User) -> None:
    make(owner, "unread")
    make(owner, "read", read=True)
    unread = services.list_notifications(recipient=owner, unread_only=True)
    assert [n.title for n in unread] == ["Announcement unread"]


def test_unread_count_counts_only_this_recipients_unread(owner: User, member: User) -> None:
    make(owner, "a")
    make(owner, "b")
    make(owner, "c", read=True)
    make(member, "d")
    assert services.unread_count(recipient=owner) == 2


def test_mark_read_sets_the_timestamp_once(owner: User) -> None:
    notification = make(owner, "a")
    marked = services.mark_read(recipient=owner, notification_id=notification.pk, now=NOW)
    assert marked is not None
    assert marked.read_at == NOW

    later = NOW + dt.timedelta(hours=1)
    again = services.mark_read(recipient=owner, notification_id=notification.pk, now=later)
    assert again is not None
    assert again.read_at == NOW, "re-marking must not move the original read time"


def test_mark_read_refuses_another_users_notification(owner: User, member: User) -> None:
    """Returns None rather than raising, so the API can answer 404 and avoid
    confirming that someone else's notification id exists."""
    theirs = make(member, "a")
    assert services.mark_read(recipient=owner, notification_id=theirs.pk, now=NOW) is None
    theirs.refresh_from_db()
    assert theirs.read_at is None


def test_mark_read_returns_none_for_a_missing_id(owner: User) -> None:
    assert services.mark_read(recipient=owner, notification_id=999_999, now=NOW) is None


def test_mark_all_read_marks_only_this_recipients_unread(owner: User, member: User) -> None:
    make(owner, "a")
    make(owner, "b")
    make(owner, "c", read=True)
    theirs = make(member, "d")

    assert services.mark_all_read(recipient=owner, now=NOW) == 2
    assert services.unread_count(recipient=owner) == 0
    theirs.refresh_from_db()
    assert theirs.read_at is None
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest domains/notifications/tests/test_inbox.py -v`
Expected: FAIL — `AttributeError: module 'domains.notifications.services' has no attribute 'list_notifications'`

- [ ] **Step 3: Append the inbox services**

Add to the imports at the top of `backend/domains/notifications/services.py`:

```python
from django.db.models import QuerySet
```

Append to the end of `backend/domains/notifications/services.py`:

```python
def list_notifications(*, recipient: User, unread_only: bool = False) -> QuerySet[Notification]:
    """This recipient's inbox, newest first (the model's default ordering)."""
    queryset = Notification.objects.filter(recipient=recipient)
    if unread_only:
        queryset = queryset.filter(read_at__isnull=True)
    return queryset


def unread_count(*, recipient: User) -> int:
    return Notification.objects.filter(recipient=recipient, read_at__isnull=True).count()


def mark_read(*, recipient: User, notification_id: int, now: dt.datetime) -> Notification | None:
    """Mark one notification read, or return None if it is not this recipient's.

    Returning None rather than raising is deliberate: the delivery layer turns it
    into a 404, which is the same answer a genuinely missing id gets. A 403 here
    would confirm that someone else's notification id exists — the no-enumeration
    rule Phase 2 established for organizations.

    Re-marking is a no-op rather than an update, so the original read time
    survives a double-click or a retried request.
    """
    notification = Notification.objects.filter(pk=notification_id, recipient=recipient).first()
    if notification is None:
        return None
    if notification.read_at is None:
        notification.read_at = now
        notification.save(update_fields=["read_at"])
    return notification


def mark_all_read(*, recipient: User, now: dt.datetime) -> int:
    """Mark every unread notification of this recipient read. Returns the count."""
    return Notification.objects.filter(recipient=recipient, read_at__isnull=True).update(
        read_at=now
    )
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `docker compose exec backend pytest domains/notifications/tests/test_inbox.py -v`
Expected: PASS — 7 passed

- [ ] **Step 5: Commit**

```bash
git add backend/domains/notifications/
git commit -m "feat: add notification inbox reads and read-state transitions"
```

---

## Task 6: Extend the email boundary with an HTML body

**Files:**
- Modify: `backend/domains/accounts/ports.py`
- Modify: `backend/integrations/email/smtp.py`
- Modify: `backend/integrations/email/console.py`
- Modify: `backend/integrations/email/queued.py`
- Modify: `backend/tasks/email.py`
- Modify: `backend/integrations/tests/test_email.py` (add cases)

**Interfaces:**
- Consumes: the existing `EmailSender` protocol.
- Produces: `EmailSender.send(*, to: str, subject: str, body: str, html: str | None = None) -> None`
  — an **additive, backward-compatible** change. Every existing three-argument caller keeps working.

- [ ] **Step 1: Write the failing test**

Append to `backend/integrations/tests/test_email.py`:

```python
@override_settings(DEFAULT_FROM_EMAIL="no-reply@example.com")
def test_smtp_sender_attaches_an_html_alternative_when_given_one() -> None:
    """A templated notification email is multipart: text for clients that want
    it, HTML for the rest. Without the alternative the HTML is simply lost."""
    with mock.patch("integrations.email.smtp.EmailMultiAlternatives") as message_class:
        SmtpEmailSender().send(
            to="a@example.com", subject="Hi", body="plain text", html="<p>rich</p>"
        )

    message_class.assert_called_once_with(
        subject="Hi",
        body="plain text",
        from_email="no-reply@example.com",
        to=["a@example.com"],
    )
    message = message_class.return_value
    message.attach_alternative.assert_called_once_with("<p>rich</p>", "text/html")
    message.send.assert_called_once_with(fail_silently=False)


@override_settings(DEFAULT_FROM_EMAIL="no-reply@example.com")
def test_smtp_sender_still_uses_plain_send_mail_without_html() -> None:
    """The existing identity emails pass no html and must not change behaviour."""
    with mock.patch("integrations.email.smtp.send_mail") as send_mail:
        SmtpEmailSender().send(to="a@example.com", subject="Hi", body="the body")

    send_mail.assert_called_once_with(
        subject="Hi",
        message="the body",
        from_email="no-reply@example.com",
        recipient_list=["a@example.com"],
        fail_silently=False,
    )


def test_console_sender_notes_the_html_part(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="integrations.email.console"):
        ConsoleEmailSender().send(
            to="a@example.com", subject="Hi", body="plain", html="<p>rich</p>"
        )
    assert "html" in caplog.text.lower()


def test_queued_sender_threads_html_through_to_the_task() -> None:
    task = mock.MagicMock()
    with mock.patch.dict(celery_app.tasks, {_SEND_EMAIL_TASK_NAME: task}):
        QueuedEmailSender().send(
            to="a@example.com", subject="Hi", body="plain", html="<p>rich</p>"
        )

    task.delay.assert_called_once_with(
        to="a@example.com", subject="Hi", body="plain", html="<p>rich</p>"
    )
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest integrations/tests/test_email.py -v`
Expected: FAIL — `TypeError: send() got an unexpected keyword argument 'html'`

- [ ] **Step 3: Extend the port**

Modify `backend/domains/accounts/ports.py` — replace the `EmailSender` class:

```python
class EmailSender(Protocol):
    """Delivers a message. Implementations live in integrations/email/.

    `html`, when given, is an alternative rendering of the same message, not a
    second message: adapters send one multipart email with `body` as the plain
    text part. It is optional so the identity emails, which are plain text, are
    unaffected.
    """

    def send(self, *, to: str, subject: str, body: str, html: str | None = None) -> None: ...
```

- [ ] **Step 4: Extend the SMTP adapter**

Replace `backend/integrations/email/smtp.py` entirely:

```python
"""An EmailSender backed by Django's configured mail backend.

Django's own EMAIL_BACKEND setting decides the transport; this class only
adapts the domain's port to it. Swapping to a provider SDK adapter changes this
file and no identity or notification flow, which is the entire point of the port.
"""

from __future__ import annotations

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, send_mail


class SmtpEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str, html: str | None = None) -> None:
        # fail_silently=False on purpose: a swallowed delivery failure is a user
        # who never receives their verification link and a log that says nothing.
        if html is None:
            send_mail(
                subject=subject,
                message=body,
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[to],
                fail_silently=False,
            )
            return

        # Multipart: `body` is the text/plain part and `html` the alternative,
        # so a text-only client still gets a readable message.
        message = EmailMultiAlternatives(
            subject=subject,
            body=body,
            from_email=settings.DEFAULT_FROM_EMAIL,
            to=[to],
        )
        message.attach_alternative(html, "text/html")
        message.send(fail_silently=False)
```

- [ ] **Step 5: Extend the console adapter**

Replace the `ConsoleEmailSender` class in `backend/integrations/email/console.py`:

```python
class ConsoleEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str, html: str | None = None) -> None:
        # The HTML part is noted but not dumped: it is long, and the readable
        # text part is what a developer actually needs to click a link from.
        has_html = "with html alternative" if html is not None else "text only"
        logger.info("EMAIL to=%s subject=%s (%s)\n%s", to, subject, has_html, body)
```

- [ ] **Step 6: Extend the queued adapter and the email task**

In `backend/integrations/email/queued.py`, replace the `QueuedEmailSender` class:

```python
class QueuedEmailSender:
    """Implements domains.accounts.ports.EmailSender."""

    def send(self, *, to: str, subject: str, body: str, html: str | None = None) -> None:
        _resolve_task().delay(to=to, subject=subject, body=body, html=html)
```

In `backend/tasks/email.py`, replace the task signature and body:

```python
def send_email_task(
    self: Any, to: str, subject: str, body: str, html: str | None = None
) -> None:
    """Deliver one message through the configured adapter.

    `self` is annotated Any because celery ships no py.typed marker and the
    bound task type cannot be named honestly here — the same compromise
    integrations/probes.py makes for `app.control`.

    The exception is logged and re-raised rather than absorbed. Re-raising is
    what marks the task FAILED in the result backend and what lets autoretry
    fire; absorbing it would make a mail outage invisible.

    `html` defaults to None so messages queued by an older worker during a
    rolling deploy — which carry no html kwarg at all — still execute.
    """
    try:
        get_email_sender().send(to=to, subject=subject, body=body, html=html)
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

- [ ] **Step 7: Run tests to verify they pass**

Run: `docker compose exec backend pytest integrations/tests/test_email.py tasks/tests/test_email.py domains/accounts/ -v`
Expected: PASS — the new html cases plus every pre-existing email and identity test still green

- [ ] **Step 8: Commit**

```bash
git add backend/domains/accounts/ports.py backend/integrations/email/ backend/tasks/email.py backend/integrations/tests/test_email.py
git commit -m "feat: allow an optional html alternative through the email boundary"
```

---

## Task 7: The Celery-backed DeliveryQueue

**Files:**
- Create: `backend/integrations/notifications/__init__.py`
- Create: `backend/integrations/notifications/queue.py`
- Test: `backend/integrations/tests/test_notification_queue.py`

**Interfaces:**
- Consumes: Task 4's `DeliveryQueue` protocol.
- Produces: `CeleryDeliveryQueue` (implements `DeliveryQueue`), `_DELIVER_TASK_NAME =
  "tasks.notifications.deliver_notification"`.

> **Note:** the task this dispatches to is created in Task 8. The registry test below is
> written now but will only pass once Task 8 lands, so it is marked `xfail(strict=True)` here
> and flipped in Task 8. Everything else in this task passes immediately.

- [ ] **Step 1: Write the failing test**

`backend/integrations/tests/test_notification_queue.py`:

```python
"""The delivery queue is the seam that keeps `celery` out of domains/.

It resolves the task by NAME rather than importing it, for exactly the reason
integrations/email/queued.py does: api/ injects this adapter, so a direct import
would create the api -> integrations -> tasks edge the layer contract forbids.
"""

from __future__ import annotations

from unittest import mock

import pytest

from config.celery import app as celery_app
from integrations.notifications.queue import _DELIVER_TASK_NAME, CeleryDeliveryQueue


def test_enqueue_dispatches_the_delivery_id_to_the_task() -> None:
    task = mock.MagicMock()
    with mock.patch.dict(celery_app.tasks, {_DELIVER_TASK_NAME: task}):
        CeleryDeliveryQueue().enqueue(delivery_id=7)

    task.delay.assert_called_once_with(delivery_id=7)


@pytest.mark.xfail(strict=True, reason="tasks/notifications.py arrives in Task 8")
def test_the_task_name_it_dispatches_by_is_actually_registered() -> None:
    # Dispatching by name trades away the import-time guarantee that the task
    # exists. This restores an equivalent guarantee at test time: the name must
    # resolve in Celery's own live registry, not merely match a literal here.
    assert _DELIVER_TASK_NAME in celery_app.tasks
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest integrations/tests/test_notification_queue.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'integrations.notifications'`

- [ ] **Step 3: Write the adapter**

`backend/integrations/notifications/__init__.py`:

```python
"""Infrastructure adapters for the notifications domain."""

from .queue import CeleryDeliveryQueue

__all__ = ["CeleryDeliveryQueue"]
```

`backend/integrations/notifications/queue.py`:

```python
"""A DeliveryQueue that hands outbound deliveries to Celery.

domains/notifications/services.emit() takes a DeliveryQueue and calls enqueue();
it must not know that Celery exists — the layering contract forbids a domain
importing celery at all.

The task is resolved BY REGISTERED NAME from Celery's live registry rather than
by importing `tasks.notifications.deliver_notification`. api/ and tasks/ are
sibling layers that must not import one another; because api/ injects this
adapter, a direct import here would create the exact api -> integrations ->
tasks edge that contract forbids. A registry lookup is a runtime string lookup,
not an import, so the edge never exists — at the cost that a renamed task fails
at runtime instead of import time. test_notification_queue.py asserts the string
against the live registry so that drift is caught by the suite instead.

The lookup returns the bound Task and we call `.delay()`, NOT
`current_app.send_task()`: send_task deliberately ignores task_always_eager (see
AlwaysEagerIgnored in celery/app/base.py), so under the test settings it would
publish to a real broker instead of running inline. This mirrors
integrations/email/queued.py exactly; see its docstring for the full reasoning.
"""

from __future__ import annotations

from typing import Any

from celery import current_app

_DELIVER_TASK_NAME = "tasks.notifications.deliver_notification"


def _resolve_task() -> Any:
    """Fetch the task from Celery's registry, populating it on a miss.

    config/celery.py autodiscovers task modules lazily, and the web process —
    which is where this adapter runs when an API request emits an event — never
    triggers that discovery. So on a cold Django server the registry does not
    contain the task and a bare lookup raises KeyError. Importing the default
    modules on the miss keeps the lookup a runtime string resolution rather than
    an import statement, so the forbidden edge still never appears. Only the
    first call pays the cost.
    """
    try:
        return current_app.tasks[_DELIVER_TASK_NAME]
    except KeyError:
        current_app.loader.import_default_modules()
        return current_app.tasks[_DELIVER_TASK_NAME]


class CeleryDeliveryQueue:
    """Implements domains.notifications.ports.DeliveryQueue."""

    def enqueue(self, *, delivery_id: int) -> None:
        _resolve_task().delay(delivery_id=delivery_id)
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `docker compose exec backend pytest integrations/tests/test_notification_queue.py -v`
Expected: PASS — 1 passed, 1 xfailed (the registry test, until Task 8)

- [ ] **Step 5: Commit**

```bash
git add backend/integrations/notifications/ backend/integrations/tests/test_notification_queue.py
git commit -m "feat: add a Celery-backed delivery queue behind the notifications port"
```

---

## Task 8: Email templates and the delivery task

**Files:**
- Create: `backend/templates/notifications/email/base.html`
- Create: `backend/templates/notifications/email/billing.payment_received.{html,txt}`
- Create: `backend/templates/notifications/email/billing.payment_failed.{html,txt}`
- Create: `backend/templates/notifications/email/billing.renewal_upcoming.{html,txt}`
- Create: `backend/templates/notifications/email/billing.subscription_canceled.{html,txt}`
- Create: `backend/templates/notifications/email/billing.subscription_expired.{html,txt}`
- Create: `backend/templates/notifications/email/system.announcement.{html,txt}`
- Create: `backend/tasks/notifications.py`
- Create: `backend/tasks/tests/test_notifications.py`
- Modify: `backend/config/settings/base.py` (`TEMPLATES["DIRS"]`)
- Modify: `backend/integrations/tests/test_notification_queue.py` (drop the xfail)

**Interfaces:**
- Consumes: Task 2 `NotificationDelivery`, Task 6 `EmailSender.send(..., html=...)`,
  Task 7 `_DELIVER_TASK_NAME`.
- Produces: Celery task `deliver_notification(delivery_id: int)` registered as
  `tasks.notifications.deliver_notification`.

- [ ] **Step 1: Write the failing test**

`backend/tasks/tests/test_notifications.py`:

```python
"""The delivery task renders and sends. It decides nothing about who gets mail."""

from __future__ import annotations

from unittest import mock

import pytest

from domains.accounts.models import User
from domains.notifications import catalogue
from domains.notifications.models import NotificationDelivery
from domains.organizations.tests.conftest import org, owner  # noqa: F401  (fixtures)
from tasks.notifications import deliver_notification

pytestmark = pytest.mark.django_db


@pytest.fixture
def delivery(owner: User) -> NotificationDelivery:
    return NotificationDelivery.objects.create(
        recipient=owner,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        channel=catalogue.EMAIL,
        subject="Payment failed",
        context={
            "title": "Payment failed",
            "body": "We could not renew Pro.",
            "data": {"plan": "pro"},
            "organization_name": "Acme",
        },
        dedup_key="billing.payment_failed:1:email:sub-1",
    )


def test_delivery_renders_both_parts_and_marks_sent(delivery: NotificationDelivery) -> None:
    with mock.patch("tasks.notifications.get_email_sender") as get_sender:
        sender = get_sender.return_value
        deliver_notification(delivery_id=delivery.pk)

    sender.send.assert_called_once()
    kwargs = sender.send.call_args.kwargs
    assert kwargs["to"] == delivery.recipient.email
    assert kwargs["subject"] == "Payment failed"
    assert "We could not renew Pro." in kwargs["body"], "the text part carries the body"
    assert "<" in kwargs["html"], "the html part must actually be html"
    assert "We could not renew Pro." in kwargs["html"]

    delivery.refresh_from_db()
    assert delivery.status == NotificationDelivery.Status.SENT
    assert delivery.sent_at is not None
    assert delivery.attempts == 1
    assert delivery.error == ""


def test_an_already_sent_delivery_is_not_sent_twice(delivery: NotificationDelivery) -> None:
    """Celery is at-least-once. A redelivered task must not re-mail the user."""
    delivery.status = NotificationDelivery.Status.SENT
    delivery.save(update_fields=["status"])

    with mock.patch("tasks.notifications.get_email_sender") as get_sender:
        deliver_notification(delivery_id=delivery.pk)

    get_sender.return_value.send.assert_not_called()


def test_a_missing_delivery_is_logged_and_does_not_raise() -> None:
    """Nothing to retry: a deleted row will never appear. Raising would retry
    five times over ten minutes for a row that cannot come back."""
    with mock.patch("tasks.notifications.get_email_sender") as get_sender:
        deliver_notification(delivery_id=999_999)
    get_sender.return_value.send.assert_not_called()


def test_a_send_failure_records_the_error_and_re_raises(
    delivery: NotificationDelivery,
) -> None:
    """Re-raising is what marks the task FAILED and lets autoretry fire.
    Swallowing it would make a mail outage invisible — the invariant."""
    with mock.patch("tasks.notifications.get_email_sender") as get_sender:
        get_sender.return_value.send.side_effect = RuntimeError("smtp is down")
        with pytest.raises(RuntimeError):
            deliver_notification(delivery_id=delivery.pk)

    delivery.refresh_from_db()
    assert delivery.attempts == 1
    assert "smtp is down" in delivery.error
    assert delivery.status == NotificationDelivery.Status.PENDING, (
        "still pending: retries remain, so it is not terminally failed yet"
    )


def test_every_catalogue_event_has_both_template_parts() -> None:
    """A missing template must be caught here, not by a user who never got mail."""
    from django.template.loader import get_template

    for event_type in catalogue.EVENTS:
        get_template(f"notifications/email/{event_type}.txt")
        get_template(f"notifications/email/{event_type}.html")
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest tasks/tests/test_notifications.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'tasks.notifications'`

- [ ] **Step 3: Register the templates directory**

Modify `backend/config/settings/base.py` — change the `TEMPLATES` `DIRS` entry:

```python
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Notification email bodies live here rather than in an app templates
        # dir: they are delivery-layer presentation for events declared in
        # domains/, and domains/ may not contain templates at all.
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        ...
```

- [ ] **Step 4: Write the base layout and the six event template pairs**

`backend/templates/notifications/email/base.html`:

```html
{# The shell every notification email extends. A product restyles THIS file and #}
{# every notification email follows. Inline styles only: mail clients discard   #}
{# <style> blocks and external stylesheets.                                     #}
<!doctype html>
<html lang="en">
  <body style="margin:0;padding:24px;background:#f5f5f5;font-family:system-ui,-apple-system,'Segoe UI',sans-serif;color:#1a1a1a;">
    <table role="presentation" style="max-width:560px;margin:0 auto;background:#ffffff;border-radius:8px;">
      <tr>
        <td style="padding:32px;">
          <h1 style="margin:0 0 16px;font-size:20px;font-weight:600;">{{ title }}</h1>
          {% block content %}{% endblock %}
          {% if organization_name %}
            <p style="margin:24px 0 0;font-size:13px;color:#666;">
              Sent regarding {{ organization_name }}.
            </p>
          {% endif %}
        </td>
      </tr>
    </table>
  </body>
</html>
```

`backend/templates/notifications/email/billing.payment_failed.html`:

```html
{% extends "notifications/email/base.html" %}
{% block content %}
  <p style="margin:0 0 16px;">{{ body }}</p>
  <p style="margin:0;">Please update your payment method to keep your subscription active.</p>
{% endblock %}
```

`backend/templates/notifications/email/billing.payment_failed.txt`:

```
{{ title }}

{{ body }}

Please update your payment method to keep your subscription active.
{% if organization_name %}
Sent regarding {{ organization_name }}.
{% endif %}
```

`backend/templates/notifications/email/billing.payment_received.html`:

```html
{% extends "notifications/email/base.html" %}
{% block content %}
  <p style="margin:0 0 16px;">{{ body }}</p>
  <p style="margin:0;">No action is needed. Thank you.</p>
{% endblock %}
```

`backend/templates/notifications/email/billing.payment_received.txt`:

```
{{ title }}

{{ body }}

No action is needed. Thank you.
{% if organization_name %}
Sent regarding {{ organization_name }}.
{% endif %}
```

`backend/templates/notifications/email/billing.renewal_upcoming.html`:

```html
{% extends "notifications/email/base.html" %}
{% block content %}
  <p style="margin:0 0 16px;">{{ body }}</p>
  <p style="margin:0;">No action is needed if your payment details are up to date.</p>
{% endblock %}
```

`backend/templates/notifications/email/billing.renewal_upcoming.txt`:

```
{{ title }}

{{ body }}

No action is needed if your payment details are up to date.
{% if organization_name %}
Sent regarding {{ organization_name }}.
{% endif %}
```

`backend/templates/notifications/email/billing.subscription_canceled.html`:

```html
{% extends "notifications/email/base.html" %}
{% block content %}
  <p style="margin:0 0 16px;">{{ body }}</p>
  <p style="margin:0;">You can resubscribe at any time from your billing settings.</p>
{% endblock %}
```

`backend/templates/notifications/email/billing.subscription_canceled.txt`:

```
{{ title }}

{{ body }}

You can resubscribe at any time from your billing settings.
{% if organization_name %}
Sent regarding {{ organization_name }}.
{% endif %}
```

`backend/templates/notifications/email/billing.subscription_expired.html`:

```html
{% extends "notifications/email/base.html" %}
{% block content %}
  <p style="margin:0 0 16px;">{{ body }}</p>
  <p style="margin:0;">Resubscribe from your billing settings to restore access.</p>
{% endblock %}
```

`backend/templates/notifications/email/billing.subscription_expired.txt`:

```
{{ title }}

{{ body }}

Resubscribe from your billing settings to restore access.
{% if organization_name %}
Sent regarding {{ organization_name }}.
{% endif %}
```

`backend/templates/notifications/email/system.announcement.html`:

```html
{% extends "notifications/email/base.html" %}
{% block content %}
  <p style="margin:0;">{{ body }}</p>
{% endblock %}
```

`backend/templates/notifications/email/system.announcement.txt`:

```
{{ title }}

{{ body }}
{% if organization_name %}
Sent regarding {{ organization_name }}.
{% endif %}
```

- [ ] **Step 5: Write the delivery task**

`backend/tasks/notifications.py`:

```python
"""Outbound notification delivery, off the request path.

Thin, exactly like tasks/email.py: this module renders and sends. It makes no
decision about WHO is notified or WHETHER they should be — domains/notifications
decided that before the delivery row was ever written.

Rendering lives here rather than in the domain because domains/ may not import
django.template at all (see AGENTS.md and backend/tests/test_architecture.py).
"""

from __future__ import annotations

import logging
from typing import Any

from celery import shared_task
from django.db.models import F
from django.template.loader import render_to_string
from django.utils import timezone

from domains.notifications import catalogue
from domains.notifications.models import NotificationDelivery
from integrations.email import get_email_sender

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="tasks.notifications.deliver_notification",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def deliver_notification(self: Any, delivery_id: int) -> None:
    """Render and send one outbound delivery, recording the outcome on the row.

    `self` is annotated Any for the same reason tasks/email.py does it: celery
    ships no py.typed marker and the bound task type cannot be named honestly.
    """
    delivery = (
        NotificationDelivery.objects.filter(pk=delivery_id).select_related("recipient").first()
    )
    if delivery is None:
        # Not raised: a row that does not exist will not exist on a retry
        # either, so retrying five times over ten minutes accomplishes nothing.
        logger.warning("notification delivery %s no longer exists; nothing to send", delivery_id)
        return

    if delivery.status == NotificationDelivery.Status.SENT:
        # Celery is at-least-once. This is the guard that keeps a redelivered
        # task from mailing the same person twice.
        return

    if delivery.channel != catalogue.EMAIL:
        logger.warning(
            "notification delivery %s has unsupported channel %s", delivery_id, delivery.channel
        )
        return

    try:
        text = render_to_string(f"notifications/email/{delivery.event_type}.txt", delivery.context)
        html = render_to_string(
            f"notifications/email/{delivery.event_type}.html", delivery.context
        )
        get_email_sender().send(
            to=delivery.recipient.email,
            subject=delivery.subject,
            body=text,
            html=html,
        )
    except Exception as exc:
        # Record the attempt before re-raising, so a delivery that is failing
        # repeatedly is visible on the row and not only in the log.
        terminal = self.request.retries >= self.max_retries
        NotificationDelivery.objects.filter(pk=delivery.pk).update(
            attempts=F("attempts") + 1,
            error=str(exc)[:1000],
            status=(
                NotificationDelivery.Status.FAILED
                if terminal
                else NotificationDelivery.Status.PENDING
            ),
        )
        logger.error(
            "notification delivery failed: id=%s event=%s to=%s attempt=%s error=%s",
            delivery.pk,
            delivery.event_type,
            delivery.recipient.email,
            self.request.retries,
            exc,
        )
        # Re-raised, never absorbed: this is what marks the task FAILED and lets
        # autoretry fire. Swallowing it would make a mail outage invisible.
        raise

    NotificationDelivery.objects.filter(pk=delivery.pk).update(
        status=NotificationDelivery.Status.SENT,
        sent_at=timezone.now(),
        attempts=F("attempts") + 1,
        error="",
    )
```

- [ ] **Step 6: Flip the xfail in the queue test**

In `backend/integrations/tests/test_notification_queue.py`, delete the
`@pytest.mark.xfail(...)` decorator line above
`test_the_task_name_it_dispatches_by_is_actually_registered`, and remove the now-unused
`import pytest` if nothing else in the file uses it.

- [ ] **Step 7: Run tests to verify they pass**

Run: `docker compose exec backend pytest tasks/tests/test_notifications.py integrations/tests/test_notification_queue.py -v`
Expected: PASS — 5 delivery tests + 2 queue tests, no xfail

- [ ] **Step 8: Commit**

```bash
git add backend/templates/ backend/tasks/notifications.py backend/tasks/tests/test_notifications.py backend/config/settings/base.py backend/integrations/tests/test_notification_queue.py
git commit -m "feat: render and deliver notification emails with per-event templates"
```

---

## Task 9: The notifications API

**Files:**
- Create: `backend/api/v1/notifications/__init__.py`
- Create: `backend/api/v1/notifications/serializers.py`
- Create: `backend/api/v1/notifications/views.py`
- Create: `backend/api/v1/notifications/urls.py`
- Create: `backend/api/v1/notifications/tests/__init__.py`
- Create: `backend/api/v1/notifications/tests/test_endpoints.py`
- Modify: `backend/api/v1/urls.py`

**Interfaces:**
- Consumes: Task 3 `preferences_matrix`/`set_preference`, Task 5 inbox services.
- Produces: routes under `/api/v1/notifications/` — `""` (list), `unread-count/`,
  `<int:pk>/read/`, `read-all/`, `preferences/`.

- [ ] **Step 1: Write the failing test**

`backend/api/v1/notifications/tests/__init__.py` — empty file.

`backend/api/v1/notifications/tests/test_endpoints.py`:

```python
"""Every notification endpoint is scoped to the caller. There is no org
permission here: a user manages their own inbox and their own preferences."""

from __future__ import annotations

import pytest
from rest_framework.test import APIClient

from domains.accounts.models import User
from domains.notifications import catalogue
from domains.notifications.models import Notification, NotificationPreference

pytestmark = pytest.mark.django_db


@pytest.fixture
def user() -> User:
    return User.objects.create_user(email="reader@example.com", password="pw-12345")


@pytest.fixture
def other() -> User:
    return User.objects.create_user(email="other@example.com", password="pw-12345")


@pytest.fixture
def client(user: User) -> APIClient:
    api = APIClient()
    api.force_authenticate(user=user)
    return api


def make(recipient: User, key: str, *, read: bool = False) -> Notification:
    from django.utils import timezone

    return Notification.objects.create(
        recipient=recipient,
        category=catalogue.SYSTEM,
        event_type=catalogue.SYSTEM_ANNOUNCEMENT,
        title=f"Announcement {key}",
        body="Body text.",
        dedup_key=f"system.announcement:{recipient.pk}:{key}",
        read_at=timezone.now() if read else None,
    )


def test_list_requires_authentication() -> None:
    assert APIClient().get("/api/v1/notifications/").status_code in (401, 403)


def test_list_returns_only_the_callers_notifications(
    client: APIClient, user: User, other: User
) -> None:
    make(user, "mine")
    make(other, "theirs")

    response = client.get("/api/v1/notifications/")

    assert response.status_code == 200
    assert [row["title"] for row in response.data["results"]] == ["Announcement mine"]


def test_list_can_filter_to_unread(client: APIClient, user: User) -> None:
    make(user, "unread")
    make(user, "read", read=True)

    response = client.get("/api/v1/notifications/?unread=true")

    assert [row["title"] for row in response.data["results"]] == ["Announcement unread"]


def test_unread_count_counts_only_the_caller(client: APIClient, user: User, other: User) -> None:
    make(user, "a")
    make(user, "b")
    make(user, "c", read=True)
    make(other, "d")

    response = client.get("/api/v1/notifications/unread-count/")

    assert response.status_code == 200
    assert response.data == {"unread": 2}


def test_mark_read_marks_the_notification(client: APIClient, user: User) -> None:
    notification = make(user, "a")

    response = client.post(f"/api/v1/notifications/{notification.pk}/read/")

    assert response.status_code == 200
    assert response.data["read_at"] is not None
    notification.refresh_from_db()
    assert notification.read_at is not None


def test_mark_read_on_another_users_notification_is_404_not_403(
    client: APIClient, other: User
) -> None:
    """403 would confirm the id exists. 404 is the no-enumeration answer Phase 2
    established for organizations, applied here for the same reason."""
    theirs = make(other, "a")

    response = client.post(f"/api/v1/notifications/{theirs.pk}/read/")

    assert response.status_code == 404
    theirs.refresh_from_db()
    assert theirs.read_at is None


def test_mark_read_on_a_missing_id_is_404(client: APIClient) -> None:
    assert client.post("/api/v1/notifications/999999/read/").status_code == 404


def test_read_all_marks_every_unread_of_the_caller(
    client: APIClient, user: User, other: User
) -> None:
    make(user, "a")
    make(user, "b")
    theirs = make(other, "c")

    response = client.post("/api/v1/notifications/read-all/")

    assert response.status_code == 200
    assert response.data == {"updated": 2}
    theirs.refresh_from_db()
    assert theirs.read_at is None


def test_preferences_returns_the_full_grid_with_defaults(client: APIClient) -> None:
    response = client.get("/api/v1/notifications/preferences/")

    assert response.status_code == 200
    by_category = {row["category"]: row for row in response.data}
    assert set(by_category) == set(catalogue.CATEGORIES)
    assert by_category[catalogue.BILLING]["channels"]["email"] is True
    assert by_category[catalogue.SYSTEM]["channels"]["email"] is False
    assert by_category[catalogue.BILLING]["label"] == "Billing and subscription"


def test_preferences_put_upserts_overrides(client: APIClient, user: User) -> None:
    response = client.put(
        "/api/v1/notifications/preferences/",
        {
            "preferences": [
                {"category": catalogue.BILLING, "channel": "email", "enabled": False},
            ]
        },
        format="json",
    )

    assert response.status_code == 200
    assert NotificationPreference.objects.filter(
        recipient=user, category=catalogue.BILLING, channel="email", enabled=False
    ).exists()
    by_category = {row["category"]: row for row in response.data}
    assert by_category[catalogue.BILLING]["channels"]["email"] is False


def test_preferences_put_rejects_an_unknown_category(client: APIClient) -> None:
    response = client.put(
        "/api/v1/notifications/preferences/",
        {"preferences": [{"category": "nope", "channel": "email", "enabled": True}]},
        format="json",
    )
    assert response.status_code == 400
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest api/v1/notifications/tests/test_endpoints.py -v`
Expected: FAIL — 404 on every route (the URLs are not registered yet)

- [ ] **Step 3: Write the serializers**

`backend/api/v1/notifications/__init__.py` — empty file.

`backend/api/v1/notifications/serializers.py`:

```python
"""Wire shapes for the notification endpoints. They shape data; they decide nothing.

Plain Serializers rather than ModelSerializers, as in api/v1/billing/serializers.py:
the preference payload is assembled by a domain service (defaults merged with
overrides) and has no single model behind it at all.
"""

from __future__ import annotations

from rest_framework import serializers

from domains.notifications import catalogue


class NotificationSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    category = serializers.CharField()
    event_type = serializers.CharField()
    title = serializers.CharField()
    body = serializers.CharField()
    data = serializers.JSONField()
    organization = serializers.SlugField(source="organization.slug", allow_null=True)
    read_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()


class UnreadCountSerializer(serializers.Serializer):
    unread = serializers.IntegerField()


class ReadAllResultSerializer(serializers.Serializer):
    updated = serializers.IntegerField()


class PreferenceRowSerializer(serializers.Serializer):
    """One category's row of the matrix: every channel, always fully populated."""

    category = serializers.CharField()
    label = serializers.CharField()
    channels = serializers.DictField(child=serializers.BooleanField())


class PreferenceUpdateSerializer(serializers.Serializer):
    """One cell of the matrix. Validated against the catalogue here so an
    unknown category is a 400 rather than a 500 from deep in a domain service."""

    category = serializers.CharField()
    channel = serializers.CharField()
    enabled = serializers.BooleanField()

    def validate_category(self, value: str) -> str:
        if value not in catalogue.CATEGORIES:
            raise serializers.ValidationError(f"Unknown category: {value}")
        return value

    def validate_channel(self, value: str) -> str:
        if value not in catalogue.CHANNELS:
            raise serializers.ValidationError(f"Unknown channel: {value}")
        return value


class PreferenceUpdateRequestSerializer(serializers.Serializer):
    preferences = PreferenceUpdateSerializer(many=True)
```

- [ ] **Step 4: Write the views**

`backend/api/v1/notifications/views.py`:

```python
"""Notification endpoints.

Every view here is scoped to request.user. There is no HasOrgPermission and no
billing.*-style permission: a notification belongs to a person, not to an
organization, so being authenticated as that person IS the authorization.

Views orchestrate; they decide nothing. Read/unread rules, preference defaults,
and scoping all live in domains/notifications/services.py.
"""

from __future__ import annotations

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from api.v1.csrf import CsrfProtectedAPIView, CsrfProtectedGenericAPIView
from domains.notifications import services

from .serializers import (
    NotificationSerializer,
    PreferenceRowSerializer,
    PreferenceUpdateRequestSerializer,
    ReadAllResultSerializer,
    UnreadCountSerializer,
)


class NotificationListView(CsrfProtectedGenericAPIView):
    """GET /api/v1/notifications/ — the caller's inbox, newest first."""

    serializer_class = NotificationSerializer

    @extend_schema(responses=NotificationSerializer(many=True))
    def get(self, request: Request) -> Response:
        # "true" only — an absent or any other value means "everything", so a
        # stray ?unread=0 cannot accidentally hide read notifications.
        unread_only = request.query_params.get("unread") == "true"
        queryset = services.list_notifications(
            recipient=request.user, unread_only=unread_only
        ).select_related("organization")

        page = self.paginate_queryset(queryset)
        serializer = NotificationSerializer(page, many=True)
        return self.get_paginated_response(serializer.data)


class UnreadCountView(CsrfProtectedAPIView):
    """GET /api/v1/notifications/unread-count/ — what the bell badge polls."""

    @extend_schema(responses=UnreadCountSerializer)
    def get(self, request: Request) -> Response:
        return Response({"unread": services.unread_count(recipient=request.user)})


class MarkReadView(CsrfProtectedAPIView):
    """POST /api/v1/notifications/<pk>/read/"""

    @extend_schema(request=None, responses=NotificationSerializer)
    def post(self, request: Request, pk: int) -> Response:
        notification = services.mark_read(
            recipient=request.user, notification_id=pk, now=timezone.now()
        )
        if notification is None:
            # 404 for "not yours" as well as "does not exist": a 403 would
            # confirm the id belongs to somebody.
            return Response({"error": {"code": "not_found", "message": "Not found."}}, status=404)
        return Response(NotificationSerializer(notification).data)


class MarkAllReadView(CsrfProtectedAPIView):
    """POST /api/v1/notifications/read-all/"""

    @extend_schema(request=None, responses=ReadAllResultSerializer)
    def post(self, request: Request) -> Response:
        updated = services.mark_all_read(recipient=request.user, now=timezone.now())
        return Response({"updated": updated})


class PreferencesView(CsrfProtectedAPIView):
    """GET/PUT /api/v1/notifications/preferences/ — the category x channel matrix."""

    @extend_schema(responses=PreferenceRowSerializer(many=True))
    def get(self, request: Request) -> Response:
        matrix = services.preferences_matrix(recipient=request.user)
        return Response(PreferenceRowSerializer(matrix, many=True).data)

    @extend_schema(
        request=PreferenceUpdateRequestSerializer,
        responses=PreferenceRowSerializer(many=True),
    )
    def put(self, request: Request) -> Response:
        payload = PreferenceUpdateRequestSerializer(data=request.data)
        payload.is_valid(raise_exception=True)

        for row in payload.validated_data["preferences"]:
            services.set_preference(
                recipient=request.user,
                category=row["category"],
                channel=row["channel"],
                enabled=row["enabled"],
            )

        # The full merged grid comes back, so the client never has to guess how
        # its partial update combined with the defaults.
        matrix = services.preferences_matrix(recipient=request.user)
        return Response(PreferenceRowSerializer(matrix, many=True).data)
```

- [ ] **Step 5: Write the URLs and register them**

`backend/api/v1/notifications/urls.py`:

```python
"""Flat, user-scoped notification routes.

Not nested under an organization, unlike billing: a notification belongs to a
person and may carry no organization at all, so there is no slug to scope by.
"""

from django.urls import path

from .views import (
    MarkAllReadView,
    MarkReadView,
    NotificationListView,
    PreferencesView,
    UnreadCountView,
)

app_name = "notifications"

urlpatterns = [
    path("", NotificationListView.as_view(), name="list"),
    path("unread-count/", UnreadCountView.as_view(), name="unread-count"),
    path("read-all/", MarkAllReadView.as_view(), name="read-all"),
    path("preferences/", PreferencesView.as_view(), name="preferences"),
    path("<int:pk>/read/", MarkReadView.as_view(), name="mark-read"),
]
```

Modify `backend/api/v1/urls.py`:

```python
urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("auth/", include("api.v1.auth.urls")),
    path("orgs/", include("api.v1.orgs.urls")),
    path("billing/", include("api.v1.billing.urls")),
    path("notifications/", include("api.v1.notifications.urls")),
]
```

- [ ] **Step 6: Run tests to verify they pass**

Run: `docker compose exec backend pytest api/v1/notifications/ -v`
Expected: PASS — 11 passed

- [ ] **Step 7: Verify the OpenAPI schema still generates**

Run: `docker compose exec backend pytest api/v1/tests/test_schema.py -v`
Expected: PASS (this is the drift check the frontend types are generated from)

- [ ] **Step 8: Commit**

```bash
git add backend/api/v1/notifications/ backend/api/v1/urls.py
git commit -m "feat: add user-scoped notification and preference endpoints"
```

---

## Task 10: Retrofit the billing emails onto the pipeline

**Files:**
- Create: `backend/integrations/notifications/dispatch.py` (`dispatch_event` + `org_owner_user`)
- Modify: `backend/integrations/notifications/__init__.py` (re-export)
- Modify: `backend/tasks/billing.py` (replace `_notify_*`)
- Test: `backend/tasks/tests/test_billing_notifications.py`

**Interfaces:**
- Consumes: Task 4 `services.emit`, Task 7 `CeleryDeliveryQueue`.
- Produces:
  - `integrations.notifications.dispatch.dispatch_event(*, event_type: str,
    recipients: Sequence[User], title: str, key: str, body: str = "",
    data: dict | None = None, organization: Organization | None = None) -> None` — the
    delivery-layer helper that injects the queue and the clock.
  - `integrations.notifications.dispatch.org_owner_user(organization) -> User | None`

> **Why `integrations/` and not `tasks/`:** both `api/` and `tasks/` need this helper (the
> webhook in Task 11 emits too), and the import contract forbids `api → tasks`. Putting it in
> `integrations/` is legal from both directions. It needs no `integrations → tasks` import
> either: it calls `domains.notifications.services.emit` with `CeleryDeliveryQueue()`, which
> already resolves the Celery task **by name**. Do **not** instead import `tasks` from `api`
> inside a function body — a nested import is still an edge, and AGENTS.md records that
> laundering an edge past static analysis was rejected in both Phase 1 and Phase 2.

- [ ] **Step 1: Write the failing test**

`backend/tasks/tests/test_billing_notifications.py`:

```python
"""The billing tasks must notify through the pipeline, not by building
subject/body strings and calling an email sender directly."""

from __future__ import annotations

import datetime as dt
from unittest import mock

import pytest

from domains.accounts.models import User
from domains.billing.models import Plan, Subscription
from domains.notifications import catalogue
from domains.notifications.models import Notification, NotificationDelivery
from domains.organizations.models import Organization
from domains.organizations.tests.conftest import org, owner  # noqa: F401  (fixtures)
from integrations.notifications import dispatch_event, org_owner_user
from tasks import billing as billing_tasks

pytestmark = pytest.mark.django_db

NOW = dt.datetime(2026, 6, 1, 12, 0, tzinfo=dt.UTC)


@pytest.fixture
def plan() -> Plan:
    return Plan.objects.create(
        group="pro",
        slug="pro-monthly",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
    )


@pytest.fixture
def subscription(org: Organization, plan: Plan) -> Subscription:
    return Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_end=NOW,
    )


def test_org_owner_user_returns_the_active_owner(org: Organization, owner: User) -> None:
    assert org_owner_user(org) == owner


def test_dispatch_event_creates_the_notification_and_delivery(
    django_capture_on_commit_callbacks, org: Organization, owner: User
) -> None:
    with django_capture_on_commit_callbacks(execute=True):
        dispatch_event(
            event_type=catalogue.PAYMENT_FAILED,
            recipients=[owner],
            title="Payment failed",
            body="We could not renew Pro.",
            organization=org,
            key="sub-1",
        )

    assert Notification.objects.filter(recipient=owner).count() == 1
    assert NotificationDelivery.objects.filter(recipient=owner).count() == 1


def test_a_failed_renewal_notifies_through_the_pipeline(
    django_capture_on_commit_callbacks,
    org: Organization,
    owner: User,
    subscription: Subscription,
) -> None:
    """No default payment method is treated as a declined charge, so this is the
    simplest real path to the failure notification."""
    gateway = mock.MagicMock()

    with django_capture_on_commit_callbacks(execute=True):
        with mock.patch("tasks.billing.get_payment_gateway", return_value=gateway):
            billing_tasks.renew_due_subscriptions()

    notification = Notification.objects.get(recipient=owner)
    assert notification.event_type == catalogue.PAYMENT_FAILED
    assert notification.category == catalogue.BILLING
    assert notification.organization == org


def test_renewal_notifications_do_not_duplicate_across_reruns(
    django_capture_on_commit_callbacks,
    org: Organization,
    owner: User,
    subscription: Subscription,
) -> None:
    """The beat schedule overlaps and tasks retry. The same due period must not
    produce two notifications — the Phase 3 lesson, applied to messaging."""
    gateway = mock.MagicMock()

    for _ in range(2):
        with django_capture_on_commit_callbacks(execute=True):
            with mock.patch("tasks.billing.get_payment_gateway", return_value=gateway):
                billing_tasks.renew_due_subscriptions()

    assert Notification.objects.filter(recipient=owner).count() == 1
    assert NotificationDelivery.objects.filter(recipient=owner).count() == 1


def test_billing_tasks_no_longer_build_email_bodies_directly() -> None:
    """A guard against the retrofit being silently reverted: the billing task
    module must not reach for an email sender at all any more."""
    from pathlib import Path

    source = Path(billing_tasks.__file__).read_text(encoding="utf-8")
    assert "QueuedEmailSender" not in source
    assert "EmailSender" not in source
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest tasks/tests/test_billing_notifications.py -v`
Expected: FAIL — `ImportError: cannot import name 'dispatch_event' from 'tasks.notifications'`

- [ ] **Step 3: Add the dispatch helper**

Create `backend/integrations/notifications/dispatch.py`:

```python
"""The delivery-layer seam for emitting notification events.

Lives in integrations/ rather than tasks/ because BOTH api/ and tasks/ emit
events, and the import contract forbids api -> tasks. api -> integrations and
tasks -> integrations are both legal, so one helper serves both.

It needs no import of tasks/ at all: emit() is handed a CeleryDeliveryQueue,
which resolves the delivery task by NAME from Celery's registry. So the
forbidden edge never exists — rather than existing and being hidden from the
linter, which AGENTS.md records being rejected in Phase 1 and again in Phase 2.
"""

from __future__ import annotations

from collections.abc import Sequence

from django.utils import timezone

from domains.accounts.models import User
from domains.notifications import services as notification_services
from domains.organizations.models import Membership, Organization
from domains.organizations.services import OWNER

from .queue import CeleryDeliveryQueue
```

```python
def org_owner_user(organization: Organization) -> User | None:
    """The organization's active Owner, or None.

    A scheduled task has no authenticated caller to notify, so it reaches for the
    owner membership instead. Mirrors tasks/billing.py::_org_owner_email, which
    still exists and still returns an ADDRESS — the payment gateway needs the
    string, this needs the User. Two helpers, one lookup, neither breaking the
    other.
    """
    membership = (
        Membership.objects.filter(
            organization=organization, role__name=OWNER, status=Membership.Status.ACTIVE
        )
        .select_related("user")
        .first()
    )
    return membership.user if membership else None


def dispatch_event(
    *,
    event_type: str,
    recipients: Sequence[User],
    title: str,
    key: str,
    body: str = "",
    data: dict[str, object] | None = None,
    organization: Organization | None = None,
) -> None:
    """Emit an event, supplying the infrastructure the domain refuses to import.

    This is the delivery-layer seam: domains/notifications/services.emit takes a
    DeliveryQueue and a clock as arguments precisely so it never imports celery
    or reads the wall clock itself. Every emitter in api/ and tasks/ goes through
    this function rather than calling emit directly, so there is one place the
    queue is injected.
    """
    if not recipients:
        return

    notification_services.emit(
        event_type=event_type,
        recipients=recipients,
        title=title,
        body=body,
        data=dict(data or {}),
        organization=organization,
        key=key,
        queue=CeleryDeliveryQueue(),
        now=timezone.now(),
    )
```

- [ ] **Step 4: Replace the billing notification helpers**

Also re-export from `backend/integrations/notifications/__init__.py`:

```python
"""Infrastructure adapters for the notifications domain."""

from .dispatch import dispatch_event, org_owner_user
from .queue import CeleryDeliveryQueue

__all__ = ["CeleryDeliveryQueue", "dispatch_event", "org_owner_user"]
```

Then in `backend/tasks/billing.py`:

1. Delete the import `from integrations.email.queued import QueuedEmailSender`.
2. Add `from integrations.notifications import dispatch_event, org_owner_user`.
3. Replace `_notify_renewal_success` and `_notify_payment_failed` entirely with:

```python
def _notify_renewal_success(*, organization, subscription: Subscription) -> None:  # type: ignore[no-untyped-def]
    """Emit the payment-received event for this subscription's current period.

    The key is the subscription plus the period being paid for, so a retried
    task or an overlapping beat run re-emits the SAME event and the domain
    dedups it, rather than notifying the owner twice for one payment.
    """
    recipient = org_owner_user(organization)
    if recipient is None:
        return
    period_end = subscription.current_period_end
    key = f"{subscription.pk}:{int(period_end.timestamp()) if period_end else 0}"
    dispatch_event(
        event_type=notification_catalogue.PAYMENT_RECEIVED,
        recipients=[recipient],
        title="Payment received",
        body=f"Your renewal for {subscription.plan.name} was successful.",
        data={"plan": subscription.plan.slug, "subscription_id": subscription.pk},
        organization=organization,
        key=key,
    )


def _notify_payment_failed(*, organization, subscription: Subscription) -> None:  # type: ignore[no-untyped-def]
    recipient = org_owner_user(organization)
    if recipient is None:
        return
    period_end = subscription.current_period_end
    key = f"{subscription.pk}:{int(period_end.timestamp()) if period_end else 0}"
    dispatch_event(
        event_type=notification_catalogue.PAYMENT_FAILED,
        recipients=[recipient],
        title="Payment failed",
        body=(
            f"We could not renew {subscription.plan.name}. "
            "Please update your payment method."
        ),
        data={"plan": subscription.plan.slug, "subscription_id": subscription.pk},
        organization=organization,
        key=key,
    )
```

4. Add the catalogue import at the top: `from domains.notifications import catalogue as notification_catalogue`.

- [ ] **Step 5: Run tests to verify they pass**

Run: `docker compose exec backend pytest tasks/ -v`
Expected: PASS — the new billing-notification tests plus every pre-existing billing task test

- [ ] **Step 6: Commit**

```bash
git add backend/tasks/
git commit -m "refactor: route billing notifications through the notification pipeline"
```

---

## Task 11: Emit on webhook, verify, cancel, and reconcile

**Files:**
- Modify: `backend/api/v1/billing/webhook.py`
- Modify: `backend/api/v1/billing/views.py`
- Modify: `backend/tasks/billing.py` (`_reconcile_one`, `expire_past_due_subscriptions`)
- Test: `backend/tasks/tests/test_reconcile_notifications.py`

**Interfaces:**
- Consumes: Task 10 `dispatch_event`, `org_owner_user`.
- Produces: no new symbols — this wires existing state changes to events.

- [ ] **Step 1: Write the failing test**

`backend/tasks/tests/test_reconcile_notifications.py`:

```python
"""Phase 3 left reconcile silently un-notifying: it activated a subscription and
created the invoice for a recovered charge, but sent nothing. Closing that gap."""

from __future__ import annotations

import datetime as dt
from unittest import mock

import pytest
from django.utils import timezone

from domains.accounts.models import User
from domains.billing.models import Plan, Subscription
from domains.notifications import catalogue
from domains.notifications.models import Notification
from domains.organizations.models import Organization
from domains.organizations.tests.conftest import org, owner  # noqa: F401  (fixtures)
from domains.payments.models import Payment
from tasks import billing as billing_tasks

pytestmark = pytest.mark.django_db


@pytest.fixture
def plan() -> Plan:
    return Plan.objects.create(
        group="pro",
        slug="pro-monthly",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
    )


def test_reconcile_notifies_when_it_recovers_a_paid_charge(
    django_capture_on_commit_callbacks, org: Organization, owner: User, plan: Plan
) -> None:
    subscription = Subscription.objects.create(
        organization=org, plan=plan, status=Subscription.Status.INCOMPLETE
    )
    stale = timezone.now() - dt.timedelta(hours=2)
    payment = Payment.objects.create(
        organization=org,
        subscription=subscription,
        amount=plan.amount,
        currency=plan.currency,
        purpose=Payment.Purpose.INITIAL,
        provider_reference="recovered-ref",
        status=Payment.Status.PENDING,
    )
    Payment.objects.filter(pk=payment.pk).update(created_at=stale)

    gateway = mock.MagicMock()
    gateway.verify_transaction.return_value = mock.MagicMock(success=True, failure_reason="")

    with django_capture_on_commit_callbacks(execute=True):
        with mock.patch("tasks.billing.get_payment_gateway", return_value=gateway):
            billing_tasks.reconcile_pending_payments()

    subscription.refresh_from_db()
    assert subscription.status == Subscription.Status.ACTIVE, "the end state, not just no crash"
    assert Notification.objects.filter(
        recipient=owner, event_type=catalogue.PAYMENT_RECEIVED
    ).exists(), "a recovered charge must notify, like verify and the webhook do"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest tasks/tests/test_reconcile_notifications.py -v`
Expected: FAIL — `AssertionError: a recovered charge must notify, like verify and the webhook do`

- [ ] **Step 3: Notify from reconcile**

In `backend/tasks/billing.py`, at the end of `_reconcile_one`'s INITIAL-purpose branch (after
the `create_invoice(...)` call), add:

```python
        _notify_renewal_success(organization=organization, subscription=subscription)
```

- [ ] **Step 4: Notify on expiry**

In `backend/tasks/billing.py`, inside `expire_past_due_subscriptions`, replace the loop body:

```python
    for subscription in billing_services.subscriptions_in_expired_grace(now=now):
        try:
            billing_services.expire(subscription=subscription, now=now)
            _notify_subscription_expired(
                organization=subscription.organization, subscription=subscription
            )
        except Exception:
            logger.exception("expiry failed for subscription=%s; continuing batch", subscription.pk)
```

And add the helper alongside the other `_notify_*` functions:

```python
def _notify_subscription_expired(*, organization, subscription: Subscription) -> None:  # type: ignore[no-untyped-def]
    recipient = org_owner_user(organization)
    if recipient is None:
        return
    dispatch_event(
        event_type=notification_catalogue.SUBSCRIPTION_EXPIRED,
        recipients=[recipient],
        title="Subscription expired",
        body=(
            f"Your {subscription.plan.name} subscription has expired. "
            "Resubscribe to restore access."
        ),
        data={"plan": subscription.plan.slug, "subscription_id": subscription.pk},
        organization=organization,
        # One expiry per subscription: the terminal state cannot recur, so the
        # subscription id alone is a stable key.
        key=f"{subscription.pk}:expired",
    )
```

- [ ] **Step 5: Notify from the webhook and the cancel endpoint**

In `backend/api/v1/billing/webhook.py`, replace the existing email notification in the
charge-success handler (the `QueuedEmailSender` call and its `_org_owner_email` use for
messaging — leave `_org_owner_email` itself in place if the gateway still needs it) with these
**module-scope** imports:

```python
from domains.notifications import catalogue as notification_catalogue
from integrations.notifications import dispatch_event, org_owner_user
```

```python
    recipient = org_owner_user(organization)
    if recipient is not None:
        dispatch_event(
            event_type=notification_catalogue.PAYMENT_RECEIVED,
            recipients=[recipient],
            title="Payment received",
            body=f"Your payment for {subscription.plan.name} was successful.",
            data={"plan": subscription.plan.slug, "subscription_id": subscription.pk},
            organization=organization,
            key=f"{subscription.pk}:{payment.provider_reference}",
        )
```

> **Layering note:** these are ordinary module-scope imports because the helper lives in
> `integrations/` (Task 10), and `api → integrations` is exactly the direction the layering
> rule intends — it is how `api/` already reaches `get_email_sender` and the payment gateway.
> Do **not** import from `tasks/` here, at module scope or inside a function body, and do
> **not** add an import-linter exemption: Phase 1 and Phase 2 both rejected hiding an edge
> from the linter as contract evasion rather than compliance.

In `backend/api/v1/billing/views.py`, in the cancel view after a successful cancellation, add
the same pattern with `SUBSCRIPTION_CANCELED`, title `"Subscription canceled"`, and
`key=f"{subscription.pk}:canceled"`.

- [ ] **Step 6: Run tests to verify they pass**

Run: `docker compose exec backend pytest tasks/ api/v1/billing/ -v`
Expected: PASS — all reconcile/webhook/cancel tests green

- [ ] **Step 7: Verify the import contract still holds**

Run: `docker compose exec backend pytest tests/test_architecture.py -v`
Expected: PASS — if `test_import_contracts_hold` fails on an `api -> tasks` edge, apply the
fallback in the layering note above.

- [ ] **Step 8: Commit**

```bash
git add backend/tasks/ backend/api/v1/billing/
git commit -m "feat: emit notifications on webhook, cancel, expiry, and reconcile"
```

---

## Task 12: Scheduled renewal reminders

**Files:**
- Modify: `backend/tasks/notifications.py` (add `send_renewal_reminders`)
- Modify: `backend/config/settings/base.py` (`NOTIFY_RENEWAL_LEAD_DAYS`)
- Modify: `backend/config/celery.py` (beat schedule)
- Modify: `.env.example`
- Modify: `scripts/test.sh` and `scripts/test.ps1` (frontend-only exclusion list)
- Test: `backend/tasks/tests/test_renewal_reminders.py`

**Interfaces:**
- Consumes: Task 10 `dispatch_event`, `org_owner_user`.
- Produces: Celery task `tasks.notifications.send_renewal_reminders`.

- [ ] **Step 1: Write the failing test**

`backend/tasks/tests/test_renewal_reminders.py`:

```python
from __future__ import annotations

import datetime as dt

import pytest
from django.test import override_settings
from django.utils import timezone

from domains.accounts.models import User
from domains.billing.models import Plan, Subscription
from domains.notifications import catalogue
from domains.notifications.models import Notification
from domains.organizations.models import Organization
from domains.organizations.tests.conftest import org, owner  # noqa: F401  (fixtures)
from tasks.notifications import send_renewal_reminders

pytestmark = pytest.mark.django_db


@pytest.fixture
def plan() -> Plan:
    return Plan.objects.create(
        group="pro",
        slug="pro-monthly",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
    )


def subscription_renewing_in(org: Organization, plan: Plan, days: int, **kwargs) -> Subscription:
    return Subscription.objects.create(
        organization=org,
        plan=plan,
        status=kwargs.pop("status", Subscription.Status.ACTIVE),
        current_period_end=timezone.now() + dt.timedelta(days=days),
        **kwargs,
    )


@override_settings(NOTIFY_RENEWAL_LEAD_DAYS=3)
def test_a_subscription_renewing_inside_the_window_is_reminded(
    django_capture_on_commit_callbacks, org: Organization, owner: User, plan: Plan
) -> None:
    subscription_renewing_in(org, plan, days=2)

    with django_capture_on_commit_callbacks(execute=True):
        send_renewal_reminders()

    notification = Notification.objects.get(recipient=owner)
    assert notification.event_type == catalogue.RENEWAL_UPCOMING


@override_settings(NOTIFY_RENEWAL_LEAD_DAYS=3)
def test_a_subscription_renewing_outside_the_window_is_not(
    django_capture_on_commit_callbacks, org: Organization, owner: User, plan: Plan
) -> None:
    subscription_renewing_in(org, plan, days=10)

    with django_capture_on_commit_callbacks(execute=True):
        send_renewal_reminders()

    assert Notification.objects.count() == 0


@override_settings(NOTIFY_RENEWAL_LEAD_DAYS=3)
def test_a_subscription_cancelling_at_period_end_is_not_reminded(
    django_capture_on_commit_callbacks, org: Organization, owner: User, plan: Plan
) -> None:
    """It is not renewing — it is ending. A "renews soon" email would be wrong."""
    subscription_renewing_in(org, plan, days=2, cancel_at_period_end=True)

    with django_capture_on_commit_callbacks(execute=True):
        send_renewal_reminders()

    assert Notification.objects.count() == 0


@override_settings(NOTIFY_RENEWAL_LEAD_DAYS=3)
def test_a_non_active_subscription_is_not_reminded(
    django_capture_on_commit_callbacks, org: Organization, owner: User, plan: Plan
) -> None:
    subscription_renewing_in(org, plan, days=2, status=Subscription.Status.PAST_DUE)

    with django_capture_on_commit_callbacks(execute=True):
        send_renewal_reminders()

    assert Notification.objects.count() == 0


@override_settings(NOTIFY_RENEWAL_LEAD_DAYS=3)
def test_a_daily_rescan_does_not_re_remind_for_the_same_period(
    django_capture_on_commit_callbacks, org: Organization, owner: User, plan: Plan
) -> None:
    """This task runs daily and the window is three days wide, so the SAME
    subscription is selected on three consecutive runs. Exactly one reminder."""
    subscription_renewing_in(org, plan, days=2)

    for _ in range(3):
        with django_capture_on_commit_callbacks(execute=True):
            send_renewal_reminders()

    assert Notification.objects.filter(recipient=owner).count() == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest tasks/tests/test_renewal_reminders.py -v`
Expected: FAIL — `ImportError: cannot import name 'send_renewal_reminders'`

- [ ] **Step 3: Add the setting**

In `backend/config/settings/base.py`, in the Payments/Billing block, append:

```python
# --- Notifications -----------------------------------------------------------
# How many days ahead of a renewal the reminder task notifies. Read by the BEAT
# and WORKER processes, not the web process — see scripts/test.sh's worker
# env-delivery guard.
NOTIFY_RENEWAL_LEAD_DAYS = env.int("NOTIFY_RENEWAL_LEAD_DAYS", default=3)
```

- [ ] **Step 4: Write the task**

Append to `backend/tasks/notifications.py`, adding these imports at the top of the file:

```python
import datetime as dt

from django.conf import settings

from domains.billing.models import Subscription
from domains.notifications import catalogue as notification_catalogue
from integrations.notifications import dispatch_event, org_owner_user
```

```python
@shared_task(
    bind=True,
    name="tasks.notifications.send_renewal_reminders",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def send_renewal_reminders(self: Any) -> None:
    """Remind owners of subscriptions renewing inside the lead window.

    Reads billing state but decides nothing about it, which is why this lives
    here and not in tasks/billing.py.

    Per-subscription failures are caught and logged so one organization's bad
    state cannot abort the batch; a systemic failure (the queryset itself) is
    left to propagate into autoretry, exactly as the billing tasks do.
    """
    now = timezone.now()
    horizon = now + dt.timedelta(days=settings.NOTIFY_RENEWAL_LEAD_DAYS)

    due = Subscription.objects.filter(
        status=Subscription.Status.ACTIVE,
        cancel_at_period_end=False,
        current_period_end__gt=now,
        current_period_end__lte=horizon,
    ).select_related("organization", "plan")

    for subscription in due:
        try:
            _remind_one(subscription=subscription)
        except Exception:
            logger.exception(
                "renewal reminder failed for subscription=%s; continuing batch",
                subscription.pk,
            )


def _remind_one(*, subscription: Subscription) -> None:
    recipient = org_owner_user(subscription.organization)
    if recipient is None:
        return

    period_end = subscription.current_period_end
    # Keyed by the period being renewed INTO, not by the run date: this task
    # runs daily and the window is several days wide, so the same subscription
    # is selected on several consecutive runs and must produce one reminder.
    key = f"{subscription.pk}:{int(period_end.timestamp()) if period_end else 0}"

    dispatch_event(
        event_type=notification_catalogue.RENEWAL_UPCOMING,
        recipients=[recipient],
        title="Your subscription renews soon",
        body=(
            f"Your {subscription.plan.name} subscription renews on "
            f"{period_end:%d %B %Y}." if period_end else
            f"Your {subscription.plan.name} subscription renews soon."
        ),
        data={"plan": subscription.plan.slug, "subscription_id": subscription.pk},
        organization=subscription.organization,
        key=key,
    )
```

- [ ] **Step 5: Schedule it**

In `backend/config/celery.py`, add to `app.conf.beat_schedule`:

```python
    "notifications-send-renewal-reminders": {
        "task": "tasks.notifications.send_renewal_reminders",
        # Daily. The dedup key is per renewal PERIOD, not per run, so a subscription
        # inside a multi-day lead window is reminded exactly once regardless.
        "schedule": 86400.0,
    },
```

- [ ] **Step 6: Document the environment variables**

In `.env.example`, add a notifications section:

```bash
# --- Notifications -----------------------------------------------------------
# How many days ahead of a renewal the reminder task emails the org owner.
# Read by celery-beat and celery-worker.
NOTIFY_RENEWAL_LEAD_DAYS=3
# How often (ms) the React notification bell polls its unread count. Browser-only.
VITE_NOTIFICATION_POLL_INTERVAL_MS=60000
```

In **both** `scripts/test.sh` and `scripts/test.ps1`, add `VITE_NOTIFICATION_POLL_INTERVAL_MS`
to the `host_or_frontend_only` exclusion list, since it never reaches a backend container:

```bash
host_or_frontend_only="BACKEND_PORT FRONTEND_PORT WEBSITE_PORT POSTGRES_PORT_HOST REDIS_PORT_HOST VITE_API_BASE_URL VITE_NOTIFICATION_POLL_INTERVAL_MS INTERNAL_API_BASE_URL PUBLIC_SITE_URL"
```

> `NOTIFY_RENEWAL_LEAD_DAYS` is deliberately **not** excluded: the guard derives its list from
> `.env.example`, so documenting it automatically asserts it reaches backend, worker, **and**
> beat. That is the Phase 3 lesson working as designed — no new hand-rolled check.

- [ ] **Step 7: Run tests to verify they pass**

Run: `docker compose exec backend pytest tasks/tests/test_renewal_reminders.py -v`
Expected: PASS — 5 passed

- [ ] **Step 8: Verify the variable actually reaches worker and beat**

```bash
docker compose up -d --force-recreate
docker compose exec -T backend printenv | grep NOTIFY_RENEWAL_LEAD_DAYS
docker compose exec -T celery-worker printenv | grep NOTIFY_RENEWAL_LEAD_DAYS
docker compose exec -T celery-beat printenv | grep NOTIFY_RENEWAL_LEAD_DAYS
```

Expected: `NOTIFY_RENEWAL_LEAD_DAYS=3` printed by **all three**. If any prints nothing, the
variable is documented but not delivered — fix `compose.yaml`'s `env_file` wiring before
continuing.

- [ ] **Step 9: Commit**

```bash
git add backend/tasks/notifications.py backend/config/ .env.example scripts/
git commit -m "feat: remind organization owners of upcoming subscription renewals"
```

---

## Task 12b: Sweep stranded PENDING deliveries

> **Added during execution**, from Task 4's review. `emit` commits a `NotificationDelivery` as
> `PENDING` and schedules the enqueue via `transaction.on_commit`. If the process dies between
> COMMIT and the callback firing — or the broker is unreachable when it fires — the row is
> committed but never enqueued, and **no later `emit` recovers it**: `get_or_create` returns
> `created=False`, so the `if created` guard skips it forever. `on_commit` provides ordering,
> not durability. This is the same class of gap as Phase 3's `reconcile`, which shipped only
> flipping stale payments to FAILED and never activated a subscription whose webhook never
> arrived. A sweep is the established mitigation in this codebase.

**Files:**
- Modify: `backend/tasks/notifications.py` (add `sweep_stranded_deliveries`)
- Modify: `backend/config/settings/base.py` (`NOTIFY_DELIVERY_STALE_AFTER_MINUTES`)
- Modify: `backend/config/celery.py` (beat schedule)
- Modify: `.env.example`
- Test: `backend/tasks/tests/test_delivery_sweep.py`

**Interfaces:**
- Consumes: Task 2 `NotificationDelivery`, Task 7 `CeleryDeliveryQueue`.
- Produces: Celery task `tasks.notifications.sweep_stranded_deliveries`.

- [ ] **Step 1: Write the failing test**

`backend/tasks/tests/test_delivery_sweep.py`:

```python
"""A delivery that commits but is never enqueued must not be stranded forever.

on_commit guarantees ORDERING (the worker never sees an invisible row), not
DURABILITY (the callback still has to actually run). A process killed between
COMMIT and callback, or a broker outage at callback time, leaves a PENDING row
that no subsequent emit will ever re-enqueue, because get_or_create reports
created=False and emit only enqueues newly created deliveries.
"""

from __future__ import annotations

import datetime as dt
from unittest import mock

import pytest
from django.test import override_settings
from django.utils import timezone

from domains.accounts.models import User
from domains.notifications import catalogue
from domains.notifications.models import NotificationDelivery
from domains.organizations.tests.conftest import org, owner  # noqa: F401  (fixtures)
from tasks.notifications import sweep_stranded_deliveries

pytestmark = pytest.mark.django_db


def make_delivery(
    recipient: User, key: str, *, status: str, age_minutes: int
) -> NotificationDelivery:
    delivery = NotificationDelivery.objects.create(
        recipient=recipient,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        channel=catalogue.EMAIL,
        status=status,
        subject="Payment failed",
        context={"title": "Payment failed", "body": "b", "data": {}, "organization_name": ""},
        dedup_key=f"billing.payment_failed:{recipient.pk}:email:{key}",
    )
    # created_at has a default, so age it with an explicit UPDATE.
    NotificationDelivery.objects.filter(pk=delivery.pk).update(
        created_at=timezone.now() - dt.timedelta(minutes=age_minutes)
    )
    delivery.refresh_from_db()
    return delivery


@override_settings(NOTIFY_DELIVERY_STALE_AFTER_MINUTES=15)
def test_a_stale_pending_delivery_is_re_enqueued(owner: User) -> None:
    stranded = make_delivery(
        owner, "stranded", status=NotificationDelivery.Status.PENDING, age_minutes=60
    )

    with mock.patch("tasks.notifications.CeleryDeliveryQueue") as queue_class:
        sweep_stranded_deliveries()

    queue_class.return_value.enqueue.assert_called_once_with(delivery_id=stranded.pk)


@override_settings(NOTIFY_DELIVERY_STALE_AFTER_MINUTES=15)
def test_a_recent_pending_delivery_is_left_alone(owner: User) -> None:
    """It was almost certainly enqueued moments ago and is simply queued.
    Sweeping it would double-send every notification the system emits."""
    make_delivery(owner, "recent", status=NotificationDelivery.Status.PENDING, age_minutes=1)

    with mock.patch("tasks.notifications.CeleryDeliveryQueue") as queue_class:
        sweep_stranded_deliveries()

    queue_class.return_value.enqueue.assert_not_called()


@override_settings(NOTIFY_DELIVERY_STALE_AFTER_MINUTES=15)
@pytest.mark.parametrize(
    "status", [NotificationDelivery.Status.SENT, NotificationDelivery.Status.FAILED]
)
def test_terminal_deliveries_are_never_swept(owner: User, status: str) -> None:
    make_delivery(owner, f"terminal-{status}", status=status, age_minutes=60)

    with mock.patch("tasks.notifications.CeleryDeliveryQueue") as queue_class:
        sweep_stranded_deliveries()

    queue_class.return_value.enqueue.assert_not_called()


@override_settings(NOTIFY_DELIVERY_STALE_AFTER_MINUTES=15)
def test_one_bad_delivery_does_not_abort_the_batch(owner: User) -> None:
    """One organization's bad state must not stop every other delivery in the
    same run — the two-level error handling tasks/billing.py established."""
    first = make_delivery(
        owner, "first", status=NotificationDelivery.Status.PENDING, age_minutes=60
    )
    second = make_delivery(
        owner, "second", status=NotificationDelivery.Status.PENDING, age_minutes=60
    )

    with mock.patch("tasks.notifications.CeleryDeliveryQueue") as queue_class:
        queue_class.return_value.enqueue.side_effect = [RuntimeError("broker down"), None]
        sweep_stranded_deliveries()

    assert queue_class.return_value.enqueue.call_count == 2
    enqueued = {call.kwargs["delivery_id"] for call in queue_class.return_value.enqueue.mock_calls}
    assert enqueued == {first.pk, second.pk}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest tasks/tests/test_delivery_sweep.py -v`
Expected: FAIL — `ImportError: cannot import name 'sweep_stranded_deliveries'`

- [ ] **Step 3: Add the setting**

In `backend/config/settings/base.py`, in the Notifications block added by Task 12:

```python
# A delivery still PENDING this long after being written was almost certainly
# never enqueued: its on_commit callback did not run (process killed between
# COMMIT and callback) or the broker was unreachable when it did. The sweep
# re-enqueues it. Mirrors RECONCILE_PENDING_AFTER_MINUTES in the billing block.
NOTIFY_DELIVERY_STALE_AFTER_MINUTES = env.int("NOTIFY_DELIVERY_STALE_AFTER_MINUTES", default=15)
```

- [ ] **Step 4: Write the sweep task**

Append to `backend/tasks/notifications.py` (import `CeleryDeliveryQueue` at module scope so
the test can patch `tasks.notifications.CeleryDeliveryQueue`):

```python
@shared_task(
    bind=True,
    name="tasks.notifications.sweep_stranded_deliveries",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def sweep_stranded_deliveries(self: Any) -> None:
    """Re-enqueue deliveries that were committed but never handed to the broker.

    Safe to run repeatedly: deliver_notification returns immediately when the
    delivery is already SENT, so re-enqueuing a delivery that was in fact queued
    all along costs one no-op task rather than a duplicate email. That is why
    this can sweep on a plain age cutoff without tracking enqueue attempts.

    Only PENDING rows are candidates — SENT and FAILED are terminal, and
    re-enqueuing a FAILED delivery would silently resurrect a message the retry
    policy already gave up on.
    """
    cutoff = timezone.now() - dt.timedelta(minutes=settings.NOTIFY_DELIVERY_STALE_AFTER_MINUTES)
    queue = CeleryDeliveryQueue()

    stranded = NotificationDelivery.objects.filter(
        status=NotificationDelivery.Status.PENDING, created_at__lte=cutoff
    )

    for delivery in stranded:
        try:
            queue.enqueue(delivery_id=delivery.pk)
        except Exception:
            # Per-delivery: logged, does not abort the batch. A systemic failure
            # (the queryset itself) still propagates into autoretry.
            logger.exception(
                "re-enqueue failed for stranded delivery=%s; continuing batch", delivery.pk
            )
```

- [ ] **Step 5: Schedule it**

In `backend/config/celery.py`, add to `app.conf.beat_schedule`:

```python
    "notifications-sweep-stranded-deliveries": {
        "task": "tasks.notifications.sweep_stranded_deliveries",
        "schedule": 900.0,
    },
```

- [ ] **Step 6: Document the variable**

In `.env.example`, under the Notifications section:

```bash
# How long a delivery may sit PENDING before the sweep assumes its enqueue was
# lost and re-sends it to the broker. Read by celery-beat and celery-worker.
NOTIFY_DELIVERY_STALE_AFTER_MINUTES=15
```

- [ ] **Step 7: Run tests to verify they pass**

Run: `docker compose exec backend pytest tasks/tests/test_delivery_sweep.py -v`
Expected: PASS — 5 passed (the terminal-status test is parametrized over SENT and FAILED)

- [ ] **Step 8: Commit**

```bash
git add backend/tasks/notifications.py backend/config/ .env.example backend/tasks/tests/test_delivery_sweep.py
git commit -m "feat: sweep notification deliveries whose enqueue was lost"
```

---

## Task 13: The DEBUG-only demo emit command

**Files:**
- Create: `backend/domains/notifications/management/__init__.py`
- Create: `backend/domains/notifications/management/commands/__init__.py`
- Create: `backend/domains/notifications/management/commands/emit_demo_notification.py`
- Test: `backend/domains/notifications/tests/test_demo_command.py`

**Interfaces:**
- Consumes: Task 4 `emit`, Task 7 `CeleryDeliveryQueue`.
- Produces: `python manage.py emit_demo_notification <email> [--title T] [--body B]`

> This exists so the Playwright e2e can produce a notification without contriving a failed
> card charge. It mirrors `issue_verification_token` and `emit_paystack_webhook`. Per the
> Phase 3 technical-debt note, do **not** extend this family further — a growing set of
> test-only commands means a real fixtures layer is overdue.

- [ ] **Step 1: Write the failing test**

`backend/domains/notifications/tests/test_demo_command.py`:

```python
from __future__ import annotations

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import override_settings

from domains.accounts.models import User
from domains.notifications import catalogue
from domains.notifications.models import Notification

pytestmark = pytest.mark.django_db


@override_settings(DEBUG=True)
def test_it_creates_an_in_app_notification(
    django_capture_on_commit_callbacks, owner: User
) -> None:
    with django_capture_on_commit_callbacks(execute=True):
        call_command("emit_demo_notification", owner.email, "--title", "Hello")

    notification = Notification.objects.get(recipient=owner)
    assert notification.title == "Hello"
    assert notification.event_type == catalogue.SYSTEM_ANNOUNCEMENT


@override_settings(DEBUG=True)
def test_an_unknown_address_fails_loudly() -> None:
    with pytest.raises(CommandError):
        call_command("emit_demo_notification", "nobody@example.com")


@override_settings(DEBUG=False)
def test_it_refuses_to_run_outside_debug(owner: User) -> None:
    with pytest.raises(CommandError):
        call_command("emit_demo_notification", owner.email)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec backend pytest domains/notifications/tests/test_demo_command.py -v`
Expected: FAIL — `CommandError: Unknown command: 'emit_demo_notification'`

- [ ] **Step 3: Write the command**

Create both `__init__.py` files (empty), then
`backend/domains/notifications/management/commands/emit_demo_notification.py`:

```python
"""Emit a system announcement to one user. Development and testing only.

This exists so the Playwright flow can put a notification in someone's bell
without having to contrive a declined card. It is a management command rather
than an API endpoint deliberately: it is reachable only by someone who can
already execute inside the container, so it grants no new capability to a
network attacker. The DEBUG guard is a second lock on the same door.

Mirrors domains/accounts/.../issue_verification_token.py and
domains/billing/.../emit_paystack_webhook.py. Per sprint_history's Phase 3
technical-debt note, this family should not grow further — a third or fourth
test-only command means a real test-fixtures layer is overdue.
"""

from __future__ import annotations

from typing import Any

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError, CommandParser
from django.utils import timezone

from domains.accounts.models import User
from domains.notifications import catalogue, services
from integrations.notifications import CeleryDeliveryQueue


class Command(BaseCommand):
    help = "Emit a demo system-announcement notification to a user (DEBUG only)."

    def add_arguments(self, parser: CommandParser) -> None:
        parser.add_argument("email", type=str)
        parser.add_argument("--title", type=str, default="Scheduled maintenance")
        parser.add_argument(
            "--body",
            type=str,
            default="The service will be briefly unavailable this weekend.",
        )

    def handle(self, *args: Any, **options: Any) -> None:
        if not settings.DEBUG:
            raise CommandError("emit_demo_notification is only available when DEBUG is true.")

        email = str(options["email"]).strip().lower()
        user = User.objects.filter(email=email).first()
        if user is None:
            raise CommandError(f"No account for {email}.")

        now = timezone.now()
        services.emit(
            event_type=catalogue.SYSTEM_ANNOUNCEMENT,
            recipients=[user],
            title=str(options["title"]),
            body=str(options["body"]),
            # Timestamped so repeated runs produce DISTINCT notifications — the
            # opposite of the billing keys, because each invocation here is a
            # genuinely new announcement, not a retry of the same one.
            key=f"demo-{int(now.timestamp())}",
            queue=CeleryDeliveryQueue(),
            now=now,
        )
        self.stdout.write(f"Emitted a demo notification to {email}.")
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `docker compose exec backend pytest domains/notifications/tests/test_demo_command.py -v`
Expected: PASS — 3 passed

- [ ] **Step 5: Run the whole backend suite**

Run: `docker compose exec backend pytest`
Expected: PASS — every test green, including `tests/test_architecture.py`

- [ ] **Step 6: Commit**

```bash
git add backend/domains/notifications/management/ backend/domains/notifications/tests/test_demo_command.py
git commit -m "feat: add a DEBUG-only demo notification command for e2e"
```

---

## Task 14: Frontend API client and generated types

**Files:**
- Modify: `frontend/src/api/schema.d.ts` (regenerated)
- Create: `frontend/src/api/notifications.ts`

**Interfaces:**
- Consumes: Task 9's endpoints.
- Produces: `NotificationRow`, `PreferenceRow`, `listNotifications`, `unreadCount`,
  `markRead`, `markAllRead`, `getPreferences`, `putPreferences`.

- [ ] **Step 1: Regenerate the OpenAPI types**

With the stack running:

```bash
docker compose exec backend python manage.py spectacular --file /tmp/schema.yaml
docker compose cp backend:/tmp/schema.yaml ./schema.yaml
cd frontend && pnpm exec openapi-typescript ../schema.yaml -o src/api/schema.d.ts && cd ..
rm schema.yaml
```

Expected: `src/api/schema.d.ts` now contains `Notification`, `PreferenceRow`,
`UnreadCount`, and `ReadAllResult` under `components['schemas']`.

> If the project already has a script for this (check `frontend/package.json` for a
> `generate:api`-style entry), **use that instead** — do not introduce a second way to do it.

- [ ] **Step 2: Write the client**

`frontend/src/api/notifications.ts`:

```typescript
/**
 * Wire shapes for `/api/v1/notifications/`.
 *
 * Response shapes come from `schema.d.ts` (generated from the backend's OpenAPI
 * schema) rather than hand-written, for the reason api/billing.ts records:
 * hand-written contracts drifted from the serializers throughout Phase 2.
 * `Paginated<T>` is still declared locally — DRF's pagination envelope is not
 * represented in the schema.
 */

import { api } from './client'
import type { components } from './schema'
import type { Paginated } from './billing'

export type NotificationRow = components['schemas']['Notification']
export type PreferenceRow = components['schemas']['PreferenceRow']

export interface UnreadCount {
  unread: number
}

export interface ReadAllResult {
  updated: number
}

/** The caller's inbox. `unreadOnly` maps to the backend's `?unread=true`. */
export const listNotifications = (unreadOnly = false): Promise<Paginated<NotificationRow>> =>
  api.get<Paginated<NotificationRow>>(
    `/api/v1/notifications/${unreadOnly ? '?unread=true' : ''}`,
  )

/** What the bell badge polls. Deliberately its own endpoint — it does not
 *  re-fetch the whole list just to count. */
export const unreadCount = (): Promise<UnreadCount> =>
  api.get<UnreadCount>('/api/v1/notifications/unread-count/')

export const markRead = (id: number): Promise<NotificationRow> =>
  api.post<NotificationRow>(`/api/v1/notifications/${id}/read/`)

export const markAllRead = (): Promise<ReadAllResult> =>
  api.post<ReadAllResult>('/api/v1/notifications/read-all/')

export const getPreferences = (): Promise<PreferenceRow[]> =>
  api.get<PreferenceRow[]>('/api/v1/notifications/preferences/')

export const putPreferences = (
  preferences: { category: string; channel: string; enabled: boolean }[],
): Promise<PreferenceRow[]> =>
  api.put<PreferenceRow[]>('/api/v1/notifications/preferences/', { preferences })
```

- [ ] **Step 3: Verify types compile**

Run: `docker compose exec frontend pnpm typecheck`
Expected: no errors

- [ ] **Step 4: Commit**

```bash
git add frontend/src/api/
git commit -m "feat: add a typed notifications API client from the generated schema"
```

---

## Task 15: The notification bell

**Files:**
- Create: `frontend/src/notifications/NotificationBell.tsx`
- Create: `frontend/src/notifications/NotificationBell.test.tsx`
- Modify: `frontend/src/App.tsx`

**Interfaces:**
- Consumes: Task 14's client.
- Produces: `<NotificationBell />`.

- [ ] **Step 1: Write the failing test**

`frontend/src/notifications/NotificationBell.test.tsx`:

```tsx
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { NotificationBell } from './NotificationBell'
import * as notifications from '../api/notifications'

function row(id: number, title: string, readAt: string | null) {
  return {
    id,
    category: 'system',
    event_type: 'system.announcement',
    title,
    body: 'Body text.',
    data: {},
    organization: null,
    read_at: readAt,
    created_at: '2026-01-01T12:00:00Z',
  }
}

afterEach(() => {
  vi.restoreAllMocks()
})

describe('NotificationBell', () => {
  it('shows the unread count as a badge', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 3 })
    vi.spyOn(notifications, 'listNotifications').mockResolvedValue({
      count: 0, next: null, previous: null, results: [],
    })

    render(<NotificationBell />)

    expect(await screen.findByText('3')).toBeInTheDocument()
  })

  it('hides the badge when there is nothing unread', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 0 })
    vi.spyOn(notifications, 'listNotifications').mockResolvedValue({
      count: 0, next: null, previous: null, results: [],
    })

    render(<NotificationBell />)

    await waitFor(() => {
      expect(screen.queryByTestId('unread-badge')).not.toBeInTheDocument()
    })
  })

  it('lists notifications when opened', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 1 })
    vi.spyOn(notifications, 'listNotifications').mockResolvedValue({
      count: 1, next: null, previous: null, results: [row(1, 'Payment failed', null)],
    })

    render(<NotificationBell />)
    await userEvent.click(await screen.findByRole('button', { name: /notifications/i }))

    expect(await screen.findByText('Payment failed')).toBeInTheDocument()
  })

  it('marks one notification read and drops the count', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 1 })
    vi.spyOn(notifications, 'listNotifications').mockResolvedValue({
      count: 1, next: null, previous: null, results: [row(1, 'Payment failed', null)],
    })
    const markRead = vi
      .spyOn(notifications, 'markRead')
      .mockResolvedValue(row(1, 'Payment failed', '2026-01-02T00:00:00Z'))

    render(<NotificationBell />)
    await userEvent.click(await screen.findByRole('button', { name: /notifications/i }))
    await userEvent.click(await screen.findByRole('button', { name: /mark read/i }))

    expect(markRead).toHaveBeenCalledWith(1)
    await waitFor(() => {
      expect(screen.queryByTestId('unread-badge')).not.toBeInTheDocument()
    })
  })

  it('marks everything read', async () => {
    vi.spyOn(notifications, 'unreadCount').mockResolvedValue({ unread: 2 })
    vi.spyOn(notifications, 'listNotifications').mockResolvedValue({
      count: 2,
      next: null,
      previous: null,
      results: [row(1, 'One', null), row(2, 'Two', null)],
    })
    const markAllRead = vi
      .spyOn(notifications, 'markAllRead')
      .mockResolvedValue({ updated: 2 })

    render(<NotificationBell />)
    await userEvent.click(await screen.findByRole('button', { name: /notifications/i }))
    await userEvent.click(await screen.findByRole('button', { name: /mark all read/i }))

    expect(markAllRead).toHaveBeenCalled()
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec frontend pnpm test NotificationBell`
Expected: FAIL — cannot resolve `./NotificationBell`

- [ ] **Step 3: Write the component**

`frontend/src/notifications/NotificationBell.tsx`:

```tsx
/**
 * The notification bell: an unread badge and a dropdown inbox.
 *
 * Polls the dedicated unread-count endpoint on an interval rather than holding a
 * socket open. That is a deliberate Phase 4 scope decision, not an oversight —
 * real-time transport is left to the product. The interval is configurable so a
 * product can tune it without editing this file.
 *
 * This component renders permission-free data: the backend scopes every response
 * to the authenticated caller, so there is nothing to gate in the UI.
 */

import { useCallback, useEffect, useState } from 'react'

import {
  listNotifications,
  markAllRead,
  markRead,
  unreadCount,
  type NotificationRow,
} from '../api/notifications'

const POLL_INTERVAL_MS = Number(
  import.meta.env.VITE_NOTIFICATION_POLL_INTERVAL_MS ?? 60000,
)

export function NotificationBell() {
  const [unread, setUnread] = useState(0)
  const [rows, setRows] = useState<NotificationRow[]>([])
  const [open, setOpen] = useState(false)

  const refreshCount = useCallback(async () => {
    try {
      const result = await unreadCount()
      setUnread(result.unread)
    } catch {
      // A failed poll is not worth surfacing: the next tick retries, and an
      // error toast every 60s during a blip is worse than a stale badge.
    }
  }, [])

  const refreshList = useCallback(async () => {
    try {
      const page = await listNotifications()
      setRows(page.results)
    } catch {
      setRows([])
    }
  }, [])

  useEffect(() => {
    void refreshCount()
    void refreshList()
    const timer = setInterval(() => {
      void refreshCount()
    }, POLL_INTERVAL_MS)
    return () => {
      clearInterval(timer)
    }
  }, [refreshCount, refreshList])

  const onMarkRead = async (id: number) => {
    await markRead(id)
    await Promise.all([refreshCount(), refreshList()])
  }

  const onMarkAllRead = async () => {
    await markAllRead()
    await Promise.all([refreshCount(), refreshList()])
  }

  return (
    <div className="notification-bell">
      <button type="button" aria-label="Notifications" onClick={() => setOpen(!open)}>
        Notifications
        {unread > 0 && <span data-testid="unread-badge">{unread}</span>}
      </button>

      {open && (
        <div role="menu" className="notification-bell__panel">
          <div className="notification-bell__header">
            <strong>Notifications</strong>
            {unread > 0 && (
              <button type="button" onClick={() => void onMarkAllRead()}>
                Mark all read
              </button>
            )}
          </div>

          {rows.length === 0 ? (
            <p>Nothing yet.</p>
          ) : (
            <ul>
              {rows.map((row) => (
                <li key={row.id} data-unread={row.read_at === null ? 'true' : 'false'}>
                  <p>{row.title}</p>
                  <p>{row.body}</p>
                  {row.read_at === null && (
                    <button type="button" onClick={() => void onMarkRead(row.id)}>
                      Mark read
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  )
}
```

- [ ] **Step 4: Mount it in the app shell**

In `frontend/src/App.tsx`, import the bell and render it in the authenticated header/nav
alongside the existing organization switcher:

```tsx
import { NotificationBell } from './notifications/NotificationBell'
```

Place `<NotificationBell />` next to `<OrganizationSwitcher />` in the authenticated layout.

- [ ] **Step 5: Run tests to verify they pass**

Run: `docker compose exec frontend pnpm test NotificationBell`
Expected: PASS — 5 passed

- [ ] **Step 6: Commit**

```bash
git add frontend/src/notifications/ frontend/src/App.tsx
git commit -m "feat: add the notification bell with unread badge and inbox"
```

---

## Task 16: The preferences page

**Files:**
- Create: `frontend/src/pages/notifications/PreferencesPage.tsx`
- Create: `frontend/src/pages/notifications/PreferencesPage.test.tsx`
- Modify: `frontend/src/App.tsx` (route)

**Interfaces:**
- Consumes: Task 14 `getPreferences`, `putPreferences`.
- Produces: `<PreferencesPage />` at route `/settings/notifications`.

- [ ] **Step 1: Write the failing test**

`frontend/src/pages/notifications/PreferencesPage.test.tsx`:

```tsx
import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { PreferencesPage } from './PreferencesPage'
import * as notifications from '../../api/notifications'

const MATRIX = [
  {
    category: 'billing',
    label: 'Billing and subscription',
    channels: { in_app: true, email: true },
  },
  {
    category: 'system',
    label: 'System announcements',
    channels: { in_app: true, email: false },
  },
]

afterEach(() => {
  vi.restoreAllMocks()
})

describe('PreferencesPage', () => {
  it('renders every category and channel with its current value', async () => {
    vi.spyOn(notifications, 'getPreferences').mockResolvedValue(MATRIX)

    render(<PreferencesPage />)

    expect(await screen.findByText('Billing and subscription')).toBeInTheDocument()
    expect(screen.getByText('System announcements')).toBeInTheDocument()

    const billingEmail = screen.getByLabelText('Billing and subscription — email')
    const systemEmail = screen.getByLabelText('System announcements — email')
    expect(billingEmail).toBeChecked()
    expect(systemEmail).not.toBeChecked()
  })

  it('sends only the toggled cell and shows the returned grid', async () => {
    vi.spyOn(notifications, 'getPreferences').mockResolvedValue(MATRIX)
    const put = vi.spyOn(notifications, 'putPreferences').mockResolvedValue([
      { ...MATRIX[0], channels: { in_app: true, email: false } },
      MATRIX[1],
    ])

    render(<PreferencesPage />)
    await userEvent.click(await screen.findByLabelText('Billing and subscription — email'))

    await waitFor(() => {
      expect(put).toHaveBeenCalledWith([
        { category: 'billing', channel: 'email', enabled: false },
      ])
    })
    await waitFor(() => {
      expect(screen.getByLabelText('Billing and subscription — email')).not.toBeChecked()
    })
  })
})
```

- [ ] **Step 2: Run test to verify it fails**

Run: `docker compose exec frontend pnpm test PreferencesPage`
Expected: FAIL — cannot resolve `./PreferencesPage`

- [ ] **Step 3: Write the page**

`frontend/src/pages/notifications/PreferencesPage.tsx`:

```tsx
/**
 * The category x channel notification preference grid.
 *
 * The backend returns the FULL grid with defaults already merged over any stored
 * overrides, so this component never needs to know what the defaults are — it
 * renders exactly what it is given. A toggle sends only the changed cell and
 * re-renders from the authoritative grid that comes back.
 */

import { useEffect, useState } from 'react'

import { getPreferences, putPreferences, type PreferenceRow } from '../../api/notifications'

const CHANNEL_LABELS: Record<string, string> = {
  in_app: 'in-app',
  email: 'email',
}

export function PreferencesPage() {
  const [rows, setRows] = useState<PreferenceRow[]>([])
  const [error, setError] = useState<string | null>(null)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    void (async () => {
      try {
        setRows(await getPreferences())
      } catch {
        setError('Could not load your notification preferences.')
      }
    })()
  }, [])

  const toggle = async (category: string, channel: string, enabled: boolean) => {
    setSaving(true)
    setError(null)
    try {
      // Only the changed cell is sent; the response is the whole merged grid.
      setRows(await putPreferences([{ category, channel, enabled }]))
    } catch {
      setError('Could not save that change.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section>
      <h1>Notification preferences</h1>
      <p>
        Choose how you hear about each kind of update. Security emails such as
        address verification and password resets are always sent.
      </p>

      {error !== null && <p role="alert">{error}</p>}

      <table>
        <thead>
          <tr>
            <th scope="col">Category</th>
            {Object.keys(CHANNEL_LABELS).map((channel) => (
              <th scope="col" key={channel}>
                {CHANNEL_LABELS[channel]}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.category}>
              <th scope="row">{row.label}</th>
              {Object.keys(CHANNEL_LABELS).map((channel) => {
                const checked = row.channels[channel] === true
                const label = `${row.label} — ${CHANNEL_LABELS[channel]}`
                return (
                  <td key={channel}>
                    <input
                      type="checkbox"
                      aria-label={label}
                      checked={checked}
                      disabled={saving}
                      onChange={() => void toggle(row.category, channel, !checked)}
                    />
                  </td>
                )
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </section>
  )
}
```

- [ ] **Step 4: Add the route**

In `frontend/src/App.tsx`, add inside the authenticated/protected routes block:

```tsx
<Route path="/settings/notifications" element={<PreferencesPage />} />
```

with `import { PreferencesPage } from './pages/notifications/PreferencesPage'`.

- [ ] **Step 5: Run tests to verify they pass**

Run: `docker compose exec frontend pnpm test PreferencesPage`
Expected: PASS — 2 passed

- [ ] **Step 6: Run the whole frontend gate**

Run: `docker compose exec frontend pnpm typecheck && docker compose exec frontend pnpm test && docker compose exec frontend pnpm lint`
Expected: all PASS

- [ ] **Step 7: Commit**

```bash
git add frontend/src/pages/notifications/ frontend/src/App.tsx
git commit -m "feat: add the notification preferences page"
```

---

## Task 17: Playwright end-to-end

**Files:**
- Create: `frontend/e2e/notifications.spec.ts`

**Interfaces:**
- Consumes: Task 13's management command, Tasks 15–16's UI, running stack.

- [ ] **Step 1: Write the failing test**

`frontend/e2e/notifications.spec.ts`:

```typescript
/**
 * The notification slice against the real stack.
 *
 * Uses the DEBUG-only emit_demo_notification command as the trigger rather than
 * contriving a declined card: this test is about the notification pipeline, and
 * routing it through billing would make a billing failure look like a
 * notification failure. Mirrors how the identity spec uses
 * issue_verification_token.
 */

import { execFileSync } from 'node:child_process'
import { expect, test } from '@playwright/test'

function emitDemoNotification(email: string, title: string): void {
  execFileSync(
    'docker',
    [
      'compose', 'exec', '-T', 'backend',
      'python', 'manage.py', 'emit_demo_notification', email, '--title', title,
    ],
    { encoding: 'utf-8' },
  )
}

test('a notification reaches the bell and can be marked read', async ({ page }) => {
  const email = `notify-${Date.now()}@example.com`
  const password = 'test-password-12345'
  const title = `Maintenance ${Date.now()}`

  // --- register + verify + log in (the established identity-spec flow) -------
  await page.goto('/register')
  await page.getByLabel(/email/i).fill(email)
  await page.getByLabel(/^password/i).fill(password)
  await page.getByRole('button', { name: /create account|register|sign up/i }).click()

  const token = execFileSync(
    'docker',
    ['compose', 'exec', '-T', 'backend', 'python', 'manage.py', 'issue_verification_token', email],
    { encoding: 'utf-8' },
  ).trim()

  await page.goto(`/verify?token=${token}`)
  await page.goto('/login')
  await page.getByLabel(/email/i).fill(email)
  await page.getByLabel(/^password/i).fill(password)
  await page.getByRole('button', { name: /log ?in|sign in/i }).click()
  await expect(page).toHaveURL(/\/(dashboard|home)?$/)

  // --- the notification appears --------------------------------------------
  emitDemoNotification(email, title)

  await page.reload()
  const bell = page.getByRole('button', { name: /notifications/i })
  await expect(page.getByTestId('unread-badge')).toHaveText('1')

  await bell.click()
  await expect(page.getByText(title)).toBeVisible()

  // --- and can be marked read ----------------------------------------------
  await page.getByRole('button', { name: /mark read/i }).first().click()
  await expect(page.getByTestId('unread-badge')).toHaveCount(0)
})

test('notification preferences persist across a reload', async ({ page }) => {
  const email = `prefs-${Date.now()}@example.com`
  const password = 'test-password-12345'

  await page.goto('/register')
  await page.getByLabel(/email/i).fill(email)
  await page.getByLabel(/^password/i).fill(password)
  await page.getByRole('button', { name: /create account|register|sign up/i }).click()

  const token = execFileSync(
    'docker',
    ['compose', 'exec', '-T', 'backend', 'python', 'manage.py', 'issue_verification_token', email],
    { encoding: 'utf-8' },
  ).trim()

  await page.goto(`/verify?token=${token}`)
  await page.goto('/login')
  await page.getByLabel(/email/i).fill(email)
  await page.getByLabel(/^password/i).fill(password)
  await page.getByRole('button', { name: /log ?in|sign in/i }).click()

  await page.goto('/settings/notifications')
  const billingEmail = page.getByLabel(/Billing and subscription — email/i)
  await expect(billingEmail).toBeChecked()

  await billingEmail.uncheck()
  await page.reload()
  await expect(page.getByLabel(/Billing and subscription — email/i)).not.toBeChecked()
})
```

- [ ] **Step 2: Run it against the running stack**

```bash
docker compose up -d
cd frontend && pnpm test:e2e notifications.spec.ts
```

Expected: FAIL initially if selectors do not match the actual rendered markup. Adjust the
**selectors in the spec** to the real UI — do not weaken the assertions (the unread badge going
from `1` to absent is the point of the test).

- [ ] **Step 3: Run the full e2e set serially**

Run: `cd frontend && pnpm test:e2e --workers=1`
Expected: PASS — health, identity, billing, and notifications specs all green.

> Per `sprint_history.md`, the 3-worker parallel default saturates a WSL2 host and produces
> spurious request timeouts, and repeated full-gate runs exhaust the register throttle
> (10/hour/IP) — flush it with `docker compose exec redis redis-cli -n 3 flushdb` if the
> register step starts failing. Neither is a product defect.

- [ ] **Step 4: Commit**

```bash
git add frontend/e2e/notifications.spec.ts
git commit -m "test: add a real-stack e2e for notification delivery and preferences"
```

---

## Task 18: Full gate from a cold volume, and close the sprint

**Files:**
- Modify: `sprint_status.md`
- Modify: `sprint_history.md`

- [ ] **Step 1: Rebuild from an empty database**

```bash
docker compose down -v
docker compose up -d --build --force-recreate --renew-anon-volumes
docker compose ps
```

Expected: all seven services healthy. A cold volume is what surfaces migration-ordering
failures a warm one hides — the Phase 1–3 discipline. `--renew-anon-volumes` is included
because a stale anonymous `/app/.venv` silently replays a pre-rebuild image.

- [ ] **Step 2: Confirm migrations applied on the cold database**

Run: `docker compose exec backend python manage.py showmigrations notifications`
Expected: `[X] 0001_initial`

- [ ] **Step 3: Confirm env delivery to all three backend services**

```bash
docker compose exec -T backend printenv | grep NOTIFY_RENEWAL_LEAD_DAYS
docker compose exec -T celery-worker printenv | grep NOTIFY_RENEWAL_LEAD_DAYS
docker compose exec -T celery-beat printenv | grep NOTIFY_RENEWAL_LEAD_DAYS
```

Expected: all three print `NOTIFY_RENEWAL_LEAD_DAYS=3`

- [ ] **Step 4: Run the full gate**

Run: `bash scripts/test.sh` (or `powershell -File scripts/test.ps1`)
Expected: `All checks passed.` — ruff, ruff format, mypy, the whole pytest suite (including
`tests/test_architecture.py`), frontend typecheck/test/lint, `astro check` + build, and all
four Playwright specs.

If the parallel e2e step flakes, re-run it serially (`cd frontend && pnpm test:e2e
--workers=1`) and record it as the known environmental effect, not a defect.

- [ ] **Step 5: Update `sprint_status.md`**

- Mark Phase 4 `✅ Complete` and Phase 5 `⬅ Next` in the roadmap table.
- Replace "Current priority" with Phase 5 — Production readiness, and carry forward the
  lessons this phase actually produced (write them from what happened, not from this plan).
- Replace the Phase 3 acceptance block with a **Phase 4 acceptance** block, checking off the
  spec's acceptance criteria against real observed output.

- [ ] **Step 6: Append the Phase 4 entry to `sprint_history.md`**

Use the established structure: Scope completed / Decisions made / Problems encountered /
Deferred work / Technical debt / Lessons learned / Recommended next steps. **Record what went
wrong** — that is the useful part of the record. Carry forward at minimum:

- The two Phase 3 crash-window items still deferred to Phase 5.
- Whether the `api → tasks` edge in Task 11 needed the `integrations/notifications/dispatch.py`
  fallback.
- That security emails remain on a second, inline email path by deliberate decision.

- [ ] **Step 7: Commit and open the PR**

```bash
git add sprint_status.md sprint_history.md
git commit -m "docs: close Phase 4 and record the sprint history"
git push -u origin feat/phase-4-communications
gh pr create --title "Phase 4 — Communications" --body "$(cat <<'EOF'
## Summary
Event-driven notification system: in-app notifications, templated HTML+text email,
category × channel preferences, background delivery, and per-delivery tracking.
Billing emails retrofitted onto the pipeline; scheduled renewal reminders added.

## Verification
Full gate green from a cold volume (`docker compose down -v`), including all four
Playwright specs.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
EOF
)"
```

---

## Self-Review

**1. Spec coverage** — every spec section maps to a task:

| Spec requirement | Task |
|---|---|
| Catalogue (channels, categories + defaults, events) | 1 |
| `Notification` / `NotificationPreference` / `NotificationDelivery` | 2 |
| Category × channel preferences, defaults merged | 3, 9, 16 |
| `emit` fan-out, idempotency, `DeliveryQueue` port, on-commit enqueue | 4 |
| Read/unread inbox state | 5, 9, 15 |
| `EmailSender` html extension | 6 |
| `CeleryDeliveryQueue`, resolve-by-name, registry test | 7 |
| HTML+text templates per event, delivery task, retry/tracking | 8 |
| API surface (list, unread-count, mark-read, read-all, preferences) | 9 |
| Billing retrofit; `_org_owner_user` added, `_org_owner_email` preserved | 10 |
| Webhook/cancel/expiry emit; reconcile notification gap closed | 11 |
| Renewal reminders + `NOTIFY_RENEWAL_LEAD_DAYS` + beat + env delivery | 12 |
| DEBUG-only demo command | 13 |
| Frontend client from generated types | 14 |
| Bell (badge, list, mark-read, polling) | 15 |
| Preferences page | 16 |
| Playwright e2e | 17 |
| Cold-volume gate, acceptance criteria, sprint docs | 18 |

**2. Placeholder scan** — clean. An earlier draft of Task 9 carried a `_unused` stub and an
unused `Any` import; both were removed rather than documented, since "delete this afterwards"
is a plan failure, not an instruction. Task 11 Step 5 and Task 15 Step 4 reference existing
app-shell/view code that must be read before editing; both name the exact insertion point and
the exact code to add, so neither is a placeholder.

**3. Type consistency** — verified across tasks: `emit(...)` keyword names (`event_type`,
`recipients`, `title`, `key`, `queue`, `now`, `body`, `data`, `organization`) are identical in
Tasks 4, 10, 12, 13. `DeliveryQueue.enqueue(*, delivery_id: int)` matches `FakeQueue` (Task 4),
`CeleryDeliveryQueue` (Task 7), and the task signature `deliver_notification(delivery_id)`
(Task 8). `channel_enabled` / `set_preference` / `preferences_matrix` signatures match between
Task 3 and Task 9's views. `NotificationDelivery.Status` members are consistent in Tasks 2, 4,
8. The catalogue constant names (`PAYMENT_RECEIVED`, `PAYMENT_FAILED`, `RENEWAL_UPCOMING`,
`SUBSCRIPTION_CANCELED`, `SUBSCRIPTION_EXPIRED`, `SYSTEM_ANNOUNCEMENT`) are used identically in
Tasks 1, 8, 10, 11, 12, 13.

**Resolved before execution (pre-flight scan):** an earlier draft had Task 11's webhook reach
`dispatch_event` from `tasks/` via a function-body import to dodge the import-linter's
`api → tasks` rule. That is the same launder-the-edge pattern AGENTS.md records being rejected
in Phase 1 (the `importlib` string lookup) and Phase 2 (the contract exemption), and it would
likely have failed anyway since import-linter walks nested imports. The helper now lives in
`backend/integrations/notifications/dispatch.py` from Task 10 onward — legal from both `api/`
and `tasks/`, and needing no `integrations → tasks` import of its own because
`CeleryDeliveryQueue` already resolves the delivery task by name.
