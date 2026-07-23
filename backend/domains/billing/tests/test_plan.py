import pytest

from domains.billing import catalogue, services
from domains.billing.models import Plan, PlanEntitlement

pytestmark = pytest.mark.django_db


def _plan(**kw: object) -> Plan:
    defaults = dict(
        group="pro",
        slug="pro-monthly",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
    )
    return Plan.objects.create(**{**defaults, **kw})


def test_plan_created_with_minor_units() -> None:
    plan = _plan()
    assert plan.amount == 500000
    assert str(plan)  # __str__ defined


def test_set_entitlement_validates_against_catalogue() -> None:
    plan = _plan()
    services.set_plan_entitlement(plan=plan, key=catalogue.SEATS, value=10)
    row = PlanEntitlement.objects.get(plan=plan, key=catalogue.SEATS)
    assert row.value == "10"


def test_set_entitlement_rejects_unknown_key() -> None:
    plan = _plan()
    with pytest.raises(catalogue.UnknownEntitlement):
        services.set_plan_entitlement(plan=plan, key="bogus", value=1)


def test_group_interval_unique() -> None:
    _plan()
    from django.db import IntegrityError

    with pytest.raises(IntegrityError):
        _plan(slug="pro-monthly-2")  # same group+interval
