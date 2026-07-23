"""Billing application workflows: orchestration over the catalogue and models."""

from __future__ import annotations

import calendar
import datetime as dt

from django.db import transaction
from django.db.models import QuerySet

from domains.billing import catalogue, errors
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


def _add_months(start: dt.datetime, months: int) -> dt.datetime:
    """Add calendar months to `start`, clamping the day to the target month's length."""
    month_index = start.month - 1 + months
    year = start.year + month_index // 12
    month = month_index % 12 + 1
    day = min(start.day, calendar.monthrange(year, month)[1])
    return start.replace(year=year, month=month, day=day)


def period_end(*, start: dt.datetime, interval: str) -> dt.datetime:
    """The end of one billing period starting at `start`, for the given plan interval."""
    if interval == Plan.Interval.ANNUAL:
        return _add_months(start, 12)
    return _add_months(start, 1)


@transaction.atomic
def start_checkout(*, organization: Organization, plan: Plan, now: dt.datetime) -> Subscription:
    """Begin a subscription for an org: TRIALING if the plan grants a trial, else
    INCOMPLETE pending a successful charge. Rejects a second non-terminal subscription."""
    if current_subscription(organization=organization) is not None:
        raise errors.AlreadySubscribed()
    if plan.trial_days > 0:
        return Subscription.objects.create(
            organization=organization,
            plan=plan,
            status=Subscription.Status.TRIALING,
            trial_end=now + dt.timedelta(days=plan.trial_days),
            created_at=now,
            updated_at=now,
        )
    return Subscription.objects.create(
        organization=organization,
        plan=plan,
        status=Subscription.Status.INCOMPLETE,
        created_at=now,
        updated_at=now,
    )


@transaction.atomic
def activate_from_charge(*, subscription: Subscription, now: dt.datetime) -> Subscription:
    """Mark a subscription ACTIVE from a successful charge and set the new billing period."""
    subscription.status = Subscription.Status.ACTIVE
    subscription.current_period_start = now
    subscription.current_period_end = period_end(start=now, interval=subscription.plan.interval)
    subscription.grace_until = None
    subscription.updated_at = now
    subscription.save(
        update_fields=[
            "status",
            "current_period_start",
            "current_period_end",
            "grace_until",
            "updated_at",
        ]
    )
    return subscription


def subscriptions_due_for_renewal(*, now: dt.datetime) -> QuerySet[Subscription]:
    """ACTIVE subscriptions whose current period has ended and need a renewal charge."""
    return Subscription.objects.filter(
        status=Subscription.Status.ACTIVE, current_period_end__lte=now
    )


def subscriptions_with_trial_ended(*, now: dt.datetime) -> QuerySet[Subscription]:
    """TRIALING subscriptions whose trial has run out."""
    return Subscription.objects.filter(status=Subscription.Status.TRIALING, trial_end__lte=now)


def subscriptions_in_expired_grace(*, now: dt.datetime) -> QuerySet[Subscription]:
    """PAST_DUE subscriptions whose grace period has run out."""
    return Subscription.objects.filter(status=Subscription.Status.PAST_DUE, grace_until__lte=now)


def _locked(subscription: Subscription) -> Subscription:
    """Re-fetch `subscription` under SELECT ... FOR UPDATE.

    Renewal (scheduled/webhook-driven) and other writers (a manual cancel, a
    concurrent webhook retry) can race the same subscription row, the same
    shape as domains.accounts.tokens.consume and the last-owner rule in
    domains.organizations.services. Every mutator below re-fetches through
    this rather than trusting the caller's possibly-stale in-memory instance.
    """
    return Subscription.objects.select_for_update().get(pk=subscription.pk)


@transaction.atomic
def renew_success(*, subscription: Subscription, now: dt.datetime) -> Subscription:
    """Apply a successful renewal charge: adopt any pending plan and extend the period."""
    sub = _locked(subscription)
    if sub.pending_plan is not None:
        sub.plan = sub.pending_plan
        sub.pending_plan = None
    start = sub.current_period_end or now
    sub.status = Subscription.Status.ACTIVE
    sub.current_period_start = start
    sub.current_period_end = period_end(start=start, interval=sub.plan.interval)
    sub.grace_until = None
    sub.updated_at = now
    sub.save(
        update_fields=[
            "plan",
            "pending_plan",
            "status",
            "current_period_start",
            "current_period_end",
            "grace_until",
            "updated_at",
        ]
    )
    return sub


@transaction.atomic
def charge_failed(*, subscription: Subscription, now: dt.datetime, grace_days: int) -> Subscription:
    """Record a failed renewal charge: move to PAST_DUE and start the grace window."""
    sub = _locked(subscription)
    sub.status = Subscription.Status.PAST_DUE
    sub.grace_until = now + dt.timedelta(days=grace_days)
    sub.updated_at = now
    sub.save(update_fields=["status", "grace_until", "updated_at"])
    return sub


@transaction.atomic
def expire(*, subscription: Subscription, now: dt.datetime) -> Subscription:
    """Terminally expire a subscription (grace period ran out, trial ran out unpaid)."""
    sub = _locked(subscription)
    sub.status = Subscription.Status.EXPIRED
    sub.updated_at = now
    sub.save(update_fields=["status", "updated_at"])
    return sub


@transaction.atomic
def cancel(*, subscription: Subscription, now: dt.datetime, at_period_end: bool) -> Subscription:
    """Cancel a subscription: at period end (stays ACTIVE, flagged) or immediately."""
    sub = _locked(subscription)
    if at_period_end:
        sub.cancel_at_period_end = True
    else:
        sub.status = Subscription.Status.CANCELED
        sub.canceled_at = now
    sub.updated_at = now
    sub.save(update_fields=["cancel_at_period_end", "status", "canceled_at", "updated_at"])
    return sub


@transaction.atomic
def finalize_scheduled_cancellation(
    *, subscription: Subscription, now: dt.datetime
) -> Subscription:
    """Finish a cancel_at_period_end subscription at renewal time: EXPIRED, not renewed."""
    sub = _locked(subscription)
    sub.status = Subscription.Status.EXPIRED
    sub.canceled_at = now
    sub.updated_at = now
    sub.save(update_fields=["status", "canceled_at", "updated_at"])
    return sub
