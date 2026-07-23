import datetime as dt

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

from domains.billing import services
from domains.billing.models import Plan, Subscription
from domains.organizations.models import Organization

pytestmark = pytest.mark.django_db
T0 = dt.datetime(2026, 1, 15, 12, 0, tzinfo=dt.UTC)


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


def _active(org: Organization, plan: Plan, end: dt.datetime) -> Subscription:
    return Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_start=T0,
        current_period_end=end,
    )


def test_renewal_extends_period(org: Organization, plan: Plan) -> None:
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub = services.renew_success(subscription=sub, now=end)
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.current_period_end == dt.datetime(2026, 3, 15, 12, 0, tzinfo=dt.UTC)


def test_pending_downgrade_applied_on_renewal(org: Organization, plan: Plan) -> None:
    cheaper = Plan.objects.create(
        group="basic",
        slug="basic-monthly",
        name="Basic",
        interval=Plan.Interval.MONTHLY,
        amount=100000,
        currency="NGN",
    )
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub.pending_plan = cheaper
    sub.save(update_fields=["pending_plan"])
    sub = services.renew_success(subscription=sub, now=end)
    assert sub.plan_id == cheaper.id
    assert sub.pending_plan is None


def test_failed_charge_enters_grace(org: Organization, plan: Plan) -> None:
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub = services.charge_failed(subscription=sub, now=end, grace_days=3)
    assert sub.status == Subscription.Status.PAST_DUE
    assert sub.grace_until == end + dt.timedelta(days=3)


def test_grace_expiry(org: Organization, plan: Plan) -> None:
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.PAST_DUE,
        grace_until=T0,
    )
    sub = services.expire(subscription=sub, now=T0)
    assert sub.status == Subscription.Status.EXPIRED


def test_cancel_at_period_end_stays_active(org: Organization, plan: Plan) -> None:
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub = services.cancel(subscription=sub, now=T0, at_period_end=True)
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.cancel_at_period_end is True


def test_immediate_cancel(org: Organization, plan: Plan) -> None:
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub = services.cancel(subscription=sub, now=T0, at_period_end=False)
    assert sub.status == Subscription.Status.CANCELED
    assert sub.canceled_at == T0


def test_renewal_of_scheduled_cancel_expires(org: Organization, plan: Plan) -> None:
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    sub.cancel_at_period_end = True
    sub.save(update_fields=["cancel_at_period_end"])
    sub = services.finalize_scheduled_cancellation(subscription=sub, now=end)
    assert sub.status == Subscription.Status.EXPIRED


def test_renewal_locks_the_row(org: Organization, plan: Plan) -> None:
    end = dt.datetime(2026, 2, 15, 12, 0, tzinfo=dt.UTC)
    sub = _active(org, plan, end)
    with CaptureQueriesContext(connection) as ctx:
        services.renew_success(subscription=sub, now=end)
    assert any("FOR UPDATE" in q["sql"].upper() for q in ctx.captured_queries)
