"""Billing catalogue data: sellable plans and what they entitle a subscriber to.

This module imports django.db and django.utils only. It must not import
django.http, django.shortcuts, django.views, django.urls, django.template,
rest_framework, api, tasks, or integrations. See backend/tests/test_architecture.py.
"""

from __future__ import annotations

from django.db import models
from django.utils import timezone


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
