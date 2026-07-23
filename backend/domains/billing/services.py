"""Billing application workflows: orchestration over the catalogue and models."""

from __future__ import annotations

from django.db import transaction

from domains.billing import catalogue
from domains.billing.models import (
    ACCESS_STATUSES,
    NON_TERMINAL_STATUSES,
    Plan,
    PlanEntitlement,
    Subscription,
)
from domains.organizations.models import Organization


@transaction.atomic
def set_plan_entitlement(*, plan: Plan, key: str, value: int | bool) -> PlanEntitlement:
    """Set (or update) a plan's value for one catalogue entitlement key."""
    catalogue.validate(key)
    row, _ = PlanEntitlement.objects.update_or_create(
        plan=plan, key=key, defaults={"value": catalogue.serialize(key, value)}
    )
    return row


def current_subscription(*, organization: Organization) -> Subscription | None:
    """The org's single non-terminal subscription, or None. The partial unique
    constraint guarantees at most one, so .first() is exact, not lossy."""
    return (
        Subscription.objects.filter(organization=organization, status__in=NON_TERMINAL_STATUSES)
        .select_related("plan")
        .first()
    )


def resolve_entitlement(*, organization: Organization, key: str) -> int | bool:
    """The org's value for an entitlement: the plan's value while the subscription
    grants access (trialing/active/past_due), else the catalogue's free-tier default."""
    entry = catalogue.get(key)
    subscription = current_subscription(organization=organization)
    if subscription is not None and subscription.status in ACCESS_STATUSES:
        row = PlanEntitlement.objects.filter(plan=subscription.plan, key=key).first()
        if row is not None:
            return catalogue.coerce(key, row.value)
    return entry.default
