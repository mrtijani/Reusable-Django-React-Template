"""The billing tasks must notify through the pipeline, not by building
subject/body strings and calling an email sender directly."""

from __future__ import annotations

import datetime as dt
from collections.abc import Callable
from unittest import mock

import pytest
from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

from domains.accounts.models import User
from domains.billing.models import Plan, Subscription
from domains.notifications import catalogue
from domains.notifications.models import Notification, NotificationDelivery
from domains.organizations.models import Organization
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
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    org: Organization,
    owner: User,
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
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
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
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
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


@pytest.mark.parametrize(
    "notify_fn",
    [billing_tasks._notify_payment_failed, billing_tasks._notify_renewal_success],
    ids=["payment_failed", "renewal_success"],
)
def test_notifying_twice_for_the_same_period_creates_one_notification(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    org: Organization,
    owner: User,
    subscription: Subscription,
    notify_fn: Callable[..., None],
) -> None:
    """Pins the dedup key itself, bypassing the two guards that make the
    task-level rerun test (above) pass regardless of whether `key` is
    deterministic: `_renew_one` short-circuits on `_already_attempted` before
    ever reaching the notify call on a second run, and `charge_failed` flips
    the subscription ACTIVE -> PAST_DUE so `subscriptions_due_for_renewal`
    (filtered on status=ACTIVE) does not even select it a second time. Only a
    direct, repeated call to the notify helper - same subscription, same
    period, same state - actually exercises whether `key` is deterministic.
    """
    for _ in range(2):
        with django_capture_on_commit_callbacks(execute=True):
            notify_fn(organization=org, subscription=subscription)

    assert Notification.objects.filter(recipient=owner).count() == 1
    assert NotificationDelivery.objects.filter(recipient=owner).count() == 1


def test_billing_modules_no_longer_build_email_bodies_directly() -> None:
    """A guard against the retrofit being silently reverted anywhere in billing.

    Scoped to `tasks/billing.py` alone once, which is exactly the gap that let
    api/v1/billing/views.py keep sending a raw, preference-bypassing email
    straight through the checkout-verify path undetected: every billing-related
    module that can emit a notification must be scanned, not just one of them.

    Read by FILE PATH rather than imported: tasks/ must not import api/ (the
    layering contract tests/test_architecture.py enforces applies to test
    modules too), so this reaches the source as text instead.
    """
    from pathlib import Path

    backend_root = Path(billing_tasks.__file__).resolve().parents[1]
    paths = [
        Path(billing_tasks.__file__),
        backend_root / "api" / "v1" / "billing" / "views.py",
        backend_root / "api" / "v1" / "billing" / "webhook.py",
    ]

    for path in paths:
        source = path.read_text(encoding="utf-8")
        assert "QueuedEmailSender" not in source, f"{path} builds a raw email directly"
        assert "EmailSender" not in source, f"{path} builds a raw email directly"
