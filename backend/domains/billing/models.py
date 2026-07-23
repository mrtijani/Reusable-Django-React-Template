"""Billing catalogue data: sellable plans and what they entitle a subscriber to.

This module imports django.db and django.utils only. It must not import
django.http, django.shortcuts, django.views, django.urls, django.template,
rest_framework, api, tasks, or integrations. See backend/tests/test_architecture.py.
"""

from __future__ import annotations

from django.db import models
from django.utils import timezone

from domains.organizations.models import Organization  # domain->domain import, allowed


class Plan(models.Model):
    """A sellable unit: a tier at one billing interval and price (minor units)."""

    class Interval(models.TextChoices):
        MONTHLY = "monthly", "Monthly"
        ANNUAL = "annual", "Annual"

    group = models.SlugField(
        max_length=100, help_text="Pairs the monthly/annual variants of one tier."
    )
    slug = models.SlugField(max_length=120, unique=True)
    name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    interval = models.CharField(max_length=10, choices=Interval.choices)
    amount = models.PositiveBigIntegerField(help_text="Integer minor units (kobo/cents).")
    currency = models.CharField(max_length=3, default="NGN")
    trial_days = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    is_public = models.BooleanField(default=True)
    display_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["display_order", "amount"]
        constraints = [
            models.UniqueConstraint(fields=["group", "interval"], name="uniq_plan_group_interval"),
        ]

    def __str__(self) -> str:
        return f"{self.name} ({self.interval})"


class PlanEntitlement(models.Model):
    """A plan's value for one entitlement key. Key validated against the catalogue in services."""

    plan = models.ForeignKey(Plan, on_delete=models.CASCADE, related_name="entitlements")
    key = models.CharField(max_length=100)
    value = models.CharField(max_length=50)

    class Meta:
        ordering = ["key"]
        constraints = [
            models.UniqueConstraint(fields=["plan", "key"], name="uniq_plan_entitlement"),
        ]

    def __str__(self) -> str:
        return f"{self.plan.slug}:{self.key}={self.value}"


class Subscription(models.Model):
    """An organization's relationship to a plan over time."""

    class Status(models.TextChoices):
        INCOMPLETE = "incomplete", "Incomplete"
        TRIALING = "trialing", "Trialing"
        ACTIVE = "active", "Active"
        PAST_DUE = "past_due", "Past due"
        CANCELED = "canceled", "Canceled"
        EXPIRED = "expired", "Expired"

    organization = models.ForeignKey(
        Organization, on_delete=models.CASCADE, related_name="subscriptions"
    )
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT, related_name="subscriptions")
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.INCOMPLETE)
    current_period_start = models.DateTimeField(null=True, blank=True)
    current_period_end = models.DateTimeField(null=True, blank=True)
    trial_end = models.DateTimeField(null=True, blank=True)
    cancel_at_period_end = models.BooleanField(default=False)
    canceled_at = models.DateTimeField(null=True, blank=True)
    grace_until = models.DateTimeField(null=True, blank=True)
    # SET_NULL, not CASCADE/PROTECT: a scheduled downgrade to a plan that is
    # later deleted must not block the deletion or take the subscription with it.
    pending_plan = models.ForeignKey(
        Plan,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="pending_subscriptions",
    )
    created_at = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # Partial: only non-terminal subscriptions collide, so an org may
            # freely accumulate canceled/expired history alongside one live one.
            models.UniqueConstraint(
                fields=["organization"],
                condition=models.Q(status__in=["incomplete", "trialing", "active", "past_due"]),
                name="uniq_active_subscription_per_org",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.organization.slug}:{self.plan.slug}:{self.status}"


NON_TERMINAL_STATUSES = frozenset(
    {
        Subscription.Status.INCOMPLETE,
        Subscription.Status.TRIALING,
        Subscription.Status.ACTIVE,
        Subscription.Status.PAST_DUE,
    }
)
ACCESS_STATUSES = frozenset(
    {
        Subscription.Status.TRIALING,
        Subscription.Status.ACTIVE,
        Subscription.Status.PAST_DUE,
    }
)
