from __future__ import annotations

import datetime as dt
from typing import Any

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
    django_capture_on_commit_callbacks: Any,
    org: Organization,  # noqa: F811  (fixture param shadows import)
    owner: User,  # noqa: F811  (fixture param shadows import)
    plan: Plan,
) -> None:
    """This task runs daily and the window is three days wide, so the SAME
    subscription is selected on three consecutive runs. Exactly one reminder."""
    subscription_renewing_in(org, plan, days=2)

    for _ in range(3):
        with django_capture_on_commit_callbacks(execute=True):
            send_renewal_reminders()

    assert Notification.objects.filter(recipient=owner).count() == 1
