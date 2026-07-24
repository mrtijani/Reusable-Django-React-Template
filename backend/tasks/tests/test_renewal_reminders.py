from __future__ import annotations

import datetime as dt
from typing import Any
from unittest.mock import patch

import pytest
from django.test import override_settings
from django.utils import timezone
from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

from domains.accounts.models import User
from domains.billing.models import Plan, Subscription
from domains.notifications import catalogue
from domains.notifications.models import Notification, NotificationDelivery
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


def subscription_renewing_in(
    org: Organization,  # noqa: F811  (fixture param shadows import)
    plan: Plan,
    days: int,
    **kwargs: Any,
) -> Subscription:
    return Subscription.objects.create(
        organization=org,
        plan=plan,
        status=kwargs.pop("status", Subscription.Status.ACTIVE),
        current_period_end=timezone.now() + dt.timedelta(days=days),
        **kwargs,
    )


@override_settings(NOTIFY_RENEWAL_LEAD_DAYS=3)
def test_a_subscription_renewing_inside_the_window_is_reminded(
    django_capture_on_commit_callbacks: Any,
    org: Organization,  # noqa: F811  (fixture param shadows import)
    owner: User,  # noqa: F811  (fixture param shadows import)
    plan: Plan,
) -> None:
    subscription_renewing_in(org, plan, days=2)

    with django_capture_on_commit_callbacks(execute=True):
        send_renewal_reminders()

    notification = Notification.objects.get(recipient=owner)
    assert notification.event_type == catalogue.RENEWAL_UPCOMING


@override_settings(NOTIFY_RENEWAL_LEAD_DAYS=3)
def test_a_subscription_renewing_outside_the_window_is_not(
    django_capture_on_commit_callbacks: Any,
    org: Organization,  # noqa: F811  (fixture param shadows import)
    owner: User,  # noqa: F811  (fixture param shadows import)
    plan: Plan,
) -> None:
    subscription_renewing_in(org, plan, days=10)

    with django_capture_on_commit_callbacks(execute=True):
        send_renewal_reminders()

    assert Notification.objects.count() == 0


@override_settings(NOTIFY_RENEWAL_LEAD_DAYS=3)
def test_a_subscription_cancelling_at_period_end_is_not_reminded(
    django_capture_on_commit_callbacks: Any,
    org: Organization,  # noqa: F811  (fixture param shadows import)
    owner: User,  # noqa: F811  (fixture param shadows import)
    plan: Plan,
) -> None:
    """It is not renewing — it is ending. A "renews soon" email would be wrong."""
    subscription_renewing_in(org, plan, days=2, cancel_at_period_end=True)

    with django_capture_on_commit_callbacks(execute=True):
        send_renewal_reminders()

    assert Notification.objects.count() == 0


@override_settings(NOTIFY_RENEWAL_LEAD_DAYS=3)
def test_a_non_active_subscription_is_not_reminded(
    django_capture_on_commit_callbacks: Any,
    org: Organization,  # noqa: F811  (fixture param shadows import)
    owner: User,  # noqa: F811  (fixture param shadows import)
    plan: Plan,
) -> None:
    subscription_renewing_in(org, plan, days=2, status=Subscription.Status.PAST_DUE)

    with django_capture_on_commit_callbacks(execute=True):
        send_renewal_reminders()

    assert Notification.objects.count() == 0


@override_settings(NOTIFY_RENEWAL_LEAD_DAYS=3)
def test_a_daily_rescan_does_not_re_remind_for_the_same_period(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    org: Organization,  # noqa: F811  (fixture param shadows import)
    owner: User,  # noqa: F811  (fixture param shadows import)
    plan: Plan,
) -> None:
    """This task runs daily and the window is three days wide, so the SAME
    subscription is selected on three consecutive runs. Exactly one reminder.

    The three runs must happen on three DIFFERENT simulated days, not the
    same instant. If all three calls ran at one wall-clock moment (as a
    tight loop would), a key built from the run date (e.g.
    `timezone.now().date()`) would be identical across all three calls too,
    and `get_or_create` would still dedup on that identical string — the
    test would pass even against the exact bug it exists to catch. Only a
    key that is stable across days (the period being renewed into) survives
    the clock actually advancing; a key derived from the run date does not.
    So `timezone.now()` inside the task is patched to walk forward one day
    per run, while the subscription's `current_period_end` stays fixed and
    inside the lead window throughout.
    """
    base = timezone.now()
    period_end = base + dt.timedelta(days=3)
    Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_end=period_end,
    )

    simulated_days = [base, base + dt.timedelta(days=1), base + dt.timedelta(days=2)]
    for day in simulated_days:
        # `current_period_end` (base + 3 days) must stay inside (day, day + 3
        # days] for the subscription to be selected on every simulated day;
        # it does, since day ranges from base to base + 2 days.
        assert period_end > day
        assert period_end <= day + dt.timedelta(days=3)

        with (
            patch("tasks.notifications.timezone.now", side_effect=lambda d=day: d),
            django_capture_on_commit_callbacks(execute=True),
        ):
            send_renewal_reminders()

    assert Notification.objects.filter(recipient=owner).count() == 1
    assert NotificationDelivery.objects.filter(recipient=owner).count() == 1

    period_end_marker = str(int(period_end.timestamp()))
    notification = Notification.objects.get(recipient=owner)
    delivery = NotificationDelivery.objects.get(recipient=owner)
    assert period_end_marker in notification.dedup_key
    assert period_end_marker in delivery.dedup_key
