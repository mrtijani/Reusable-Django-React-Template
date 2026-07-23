"""Billing application workflows: orchestration over the catalogue and models."""

from __future__ import annotations

from django.db import transaction

from domains.billing import catalogue
from domains.billing.models import Plan, PlanEntitlement


@transaction.atomic
def set_plan_entitlement(*, plan: Plan, key: str, value: int | bool) -> PlanEntitlement:
    """Set (or update) a plan's value for one catalogue entitlement key."""
    catalogue.validate(key)
    row, _ = PlanEntitlement.objects.update_or_create(
        plan=plan, key=key, defaults={"value": catalogue.serialize(key, value)}
    )
    return row
