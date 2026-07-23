import datetime as dt

import pytest

from domains.billing import errors, services
from domains.billing.models import Plan, Subscription
from domains.organizations.models import Organization

pytestmark = pytest.mark.django_db
START = dt.datetime(2026, 1, 1, 0, 0, tzinfo=dt.UTC)
END = dt.datetime(2026, 1, 31, 0, 0, tzinfo=dt.UTC)  # 30-day period


@pytest.fixture
def basic() -> Plan:
    return Plan.objects.create(
        group="basic",
        slug="basic-m",
        name="Basic",
        interval=Plan.Interval.MONTHLY,
        amount=100000,
        currency="NGN",
    )


@pytest.fixture
def pro() -> Plan:
    return Plan.objects.create(
        group="pro",
        slug="pro-m",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
    )


def _sub(org: Organization, plan: Plan) -> Subscription:
    return Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_start=START,
        current_period_end=END,
    )


def test_upgrade_charges_prorated_remainder(org: Organization, basic: Plan, pro: Plan) -> None:
    sub = _sub(org, basic)
    halfway = dt.datetime(2026, 1, 16, 0, 0, tzinfo=dt.UTC)  # 15 of 30 days left
    sub, charge = services.change_plan(subscription=sub, new_plan=pro, now=halfway)
    # 15/30 * (500000-100000) = 200000
    assert charge == 200000
    assert sub.plan_id == pro.id
    assert sub.current_period_end == END  # period unchanged on upgrade


def test_upgrade_at_period_end_charges_zero(org: Organization, basic: Plan, pro: Plan) -> None:
    sub = _sub(org, basic)
    sub, charge = services.change_plan(subscription=sub, new_plan=pro, now=END)
    assert charge == 0


def test_downgrade_schedules_pending(org: Organization, basic: Plan, pro: Plan) -> None:
    sub = _sub(org, pro)
    sub, charge = services.change_plan(subscription=sub, new_plan=basic, now=START)
    assert charge == 0
    assert sub.pending_plan_id == basic.id
    assert sub.plan_id == pro.id  # unchanged until renewal


def test_same_plan_rejected(org: Organization, pro: Plan) -> None:
    sub = _sub(org, pro)
    with pytest.raises(errors.SamePlan):
        services.change_plan(subscription=sub, new_plan=pro, now=START)


def test_proration_rounds_half_up(org: Organization) -> None:
    # remaining fraction 1/3, delta 100 -> 33.33 -> 33
    old = Plan.objects.create(
        group="a", slug="a", name="A", interval=Plan.Interval.MONTHLY, amount=0, currency="NGN"
    )
    new = Plan.objects.create(
        group="b", slug="b", name="B", interval=Plan.Interval.MONTHLY, amount=100, currency="NGN"
    )
    p_start = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
    p_end = dt.datetime(2026, 1, 4, tzinfo=dt.UTC)  # 3 days
    now = dt.datetime(2026, 1, 3, tzinfo=dt.UTC)  # 1 day left
    assert (
        services.proration_amount(
            old_plan=old, new_plan=new, period_start=p_start, period_end=p_end, now=now
        )
        == 33
    )


def test_proration_now_before_period_start_clamped(org: Organization) -> None:
    """now earlier than period_start must not exceed a 100% remaining fraction."""
    old = Plan.objects.create(
        group="c", slug="c", name="C", interval=Plan.Interval.MONTHLY, amount=0, currency="NGN"
    )
    new = Plan.objects.create(
        group="d", slug="d", name="D", interval=Plan.Interval.MONTHLY, amount=100, currency="NGN"
    )
    p_start = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
    p_end = dt.datetime(2026, 1, 4, tzinfo=dt.UTC)
    now = dt.datetime(2025, 12, 30, tzinfo=dt.UTC)  # before period_start
    assert (
        services.proration_amount(
            old_plan=old, new_plan=new, period_start=p_start, period_end=p_end, now=now
        )
        == 100
    )


def test_proration_now_after_period_end_is_zero(org: Organization) -> None:
    """now past period_end must clamp to a zero (not negative) remaining fraction."""
    old = Plan.objects.create(
        group="e", slug="e", name="E", interval=Plan.Interval.MONTHLY, amount=0, currency="NGN"
    )
    new = Plan.objects.create(
        group="f", slug="f", name="F", interval=Plan.Interval.MONTHLY, amount=100, currency="NGN"
    )
    p_start = dt.datetime(2026, 1, 1, tzinfo=dt.UTC)
    p_end = dt.datetime(2026, 1, 4, tzinfo=dt.UTC)
    now = dt.datetime(2026, 1, 10, tzinfo=dt.UTC)  # after period_end
    assert (
        services.proration_amount(
            old_plan=old, new_plan=new, period_start=p_start, period_end=p_end, now=now
        )
        == 0
    )
