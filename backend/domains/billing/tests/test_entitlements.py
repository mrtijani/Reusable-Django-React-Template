import pytest

from domains.billing import catalogue, services
from domains.billing.models import Plan, Subscription
from domains.organizations.models import Organization

pytestmark = pytest.mark.django_db


@pytest.fixture
def pro() -> Plan:
    plan = Plan.objects.create(
        group="pro",
        slug="pro-monthly",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
    )
    services.set_plan_entitlement(plan=plan, key=catalogue.SEATS, value=10)
    services.set_plan_entitlement(plan=plan, key=catalogue.API_ACCESS, value=True)
    return plan


def test_no_subscription_returns_free_tier_default(org: Organization) -> None:
    assert services.resolve_entitlement(organization=org, key=catalogue.SEATS) == 1
    assert services.resolve_entitlement(organization=org, key=catalogue.API_ACCESS) is False


def test_active_subscription_returns_plan_value(org: Organization, pro: Plan) -> None:
    Subscription.objects.create(organization=org, plan=pro, status=Subscription.Status.ACTIVE)
    assert services.resolve_entitlement(organization=org, key=catalogue.SEATS) == 10
    assert services.resolve_entitlement(organization=org, key=catalogue.API_ACCESS) is True


def test_grace_retains_entitlements(org: Organization, pro: Plan) -> None:
    Subscription.objects.create(organization=org, plan=pro, status=Subscription.Status.PAST_DUE)
    assert services.resolve_entitlement(organization=org, key=catalogue.SEATS) == 10


def test_expired_falls_back_to_default(org: Organization, pro: Plan) -> None:
    Subscription.objects.create(organization=org, plan=pro, status=Subscription.Status.EXPIRED)
    assert services.resolve_entitlement(organization=org, key=catalogue.SEATS) == 1
