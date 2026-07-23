import datetime as dt

import pytest

from domains.billing import errors, services
from domains.billing.models import Plan, Subscription
from domains.organizations.models import Organization

pytestmark = pytest.mark.django_db
T0 = dt.datetime(2026, 1, 15, 12, 0, tzinfo=dt.UTC)


def _plan(trial_days: int = 0) -> Plan:
    return Plan.objects.create(
        group=f"pro-{trial_days}",
        slug=f"pro-{trial_days}",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
        trial_days=trial_days,
    )


def test_checkout_without_trial_is_incomplete(org: Organization) -> None:
    sub = services.start_checkout(organization=org, plan=_plan(), now=T0)
    assert sub.status == Subscription.Status.INCOMPLETE
    assert sub.trial_end is None


def test_checkout_with_trial_is_trialing(org: Organization) -> None:
    sub = services.start_checkout(organization=org, plan=_plan(trial_days=14), now=T0)
    assert sub.status == Subscription.Status.TRIALING
    assert sub.trial_end == dt.datetime(2026, 1, 29, 12, 0, tzinfo=dt.UTC)


def test_double_checkout_rejected(org: Organization) -> None:
    services.start_checkout(organization=org, plan=_plan(), now=T0)
    with pytest.raises(errors.AlreadySubscribed):
        services.start_checkout(organization=org, plan=_plan(trial_days=1), now=T0)


def test_activation_sets_active_period(org: Organization) -> None:
    sub = services.start_checkout(organization=org, plan=_plan(), now=T0)
    sub = services.activate_from_charge(subscription=sub, now=T0)
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.current_period_start == T0
    assert sub.current_period_end == dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)


def test_period_end_month_rollover_clamps_day() -> None:
    start = dt.datetime(2026, 1, 31, 12, 0, tzinfo=dt.UTC)
    assert services.period_end(start=start, interval=Plan.Interval.MONTHLY) == dt.datetime(
        2026, 2, 28, 12, 0, tzinfo=dt.UTC
    )
