import datetime as dt

import pytest
from django.db import IntegrityError

from domains.billing.models import ACCESS_STATUSES, NON_TERMINAL_STATUSES, Plan, Subscription
from domains.organizations.models import Organization

pytestmark = pytest.mark.django_db
T0 = dt.datetime(2026, 1, 1, 12, 0, tzinfo=dt.UTC)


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


def test_status_sets_defined() -> None:
    assert ACCESS_STATUSES == {"trialing", "active", "past_due"}
    assert "canceled" not in NON_TERMINAL_STATUSES and "expired" not in NON_TERMINAL_STATUSES
    assert {"incomplete", "trialing", "active", "past_due"} == NON_TERMINAL_STATUSES


def test_one_non_terminal_subscription_per_org(org: Organization, plan: Plan) -> None:
    Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.ACTIVE)
    with pytest.raises(IntegrityError):
        Subscription.objects.create(
            organization=org, plan=plan, status=Subscription.Status.INCOMPLETE
        )


def test_terminal_subscriptions_do_not_collide(org: Organization, plan: Plan) -> None:
    Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.EXPIRED)
    Subscription.objects.create(organization=org, plan=plan, status=Subscription.Status.CANCELED)
    Subscription.objects.create(
        organization=org, plan=plan, status=Subscription.Status.ACTIVE
    )  # ok
