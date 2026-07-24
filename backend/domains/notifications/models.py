"""Notification records: the in-app inbox, user preferences, and delivery tracking.

This module imports django.db, django.conf and django.utils only. It must not
import django.http, django.shortcuts, django.views, django.urls, django.template,
rest_framework, api, tasks, or integrations. See backend/tests/test_architecture.py.

`category` and `channel` are plain CharFields rather than TextChoices, and are
validated against domains/notifications/catalogue.py in services — exactly as
PlanEntitlement.key is. Baking the vocabulary into `choices` would mean a product
adding a category has to ship a migration for what is a code-level constant.
"""

from __future__ import annotations

from django.conf import settings
from django.db import models
from django.utils import timezone

from domains.organizations.models import Organization  # domain->domain import, allowed


class Notification(models.Model):
    """One in-app inbox item for one recipient.

    Created only when the in-app channel is enabled for the recipient's category
    preference — the row's existence IS the in-app delivery record, which is why
    there is no channel="in_app" NotificationDelivery alongside it.
    """

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    # Context, not ownership: billing/membership events set it, account-level
    # events leave it null. The bell shows a user's notifications across orgs.
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notifications",
    )
    category = models.CharField(max_length=50)
    event_type = models.CharField(max_length=100)
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    # Unique: this is what makes a re-emitted event (task retry, redelivery,
    # overlapping beat run) a no-op rather than a duplicate in someone's bell.
    dedup_key = models.CharField(max_length=255, unique=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "-created_at"], name="notif_recipient_recent_idx"),
            models.Index(fields=["recipient", "read_at"], name="notif_recipient_read_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.recipient_id}:{self.event_type}"


class NotificationPreference(models.Model):
    """One recipient's override for one category on one channel.

    Rows exist ONLY where a user has overridden a default, so a new user needs no
    backfill: an absent row means "use the catalogue default".
    """

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_preferences",
    )
    category = models.CharField(max_length=50)
    channel = models.CharField(max_length=20)
    enabled = models.BooleanField()

    class Meta:
        ordering = ["category", "channel"]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "category", "channel"],
                name="uniq_notification_preference",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.recipient_id}:{self.category}:{self.channel}={self.enabled}"


class NotificationDelivery(models.Model):
    """A tracked attempt to deliver one event to one recipient on one OUTBOUND channel.

    Outbound only (email today; SMS/push are where this extends). In-app needs no
    row here because the Notification itself is the record.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notification_deliveries",
    )
    organization = models.ForeignKey(
        Organization,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="notification_deliveries",
    )
    category = models.CharField(max_length=50)
    event_type = models.CharField(max_length=100)
    channel = models.CharField(max_length=20)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    # The emitter's in-app title doubles as the email subject, so one string
    # serves both surfaces and only the BODY is templated.
    subject = models.CharField(max_length=255, blank=True)
    # Everything the template needs, captured at emit time so the delivery is
    # self-contained and re-renderable on a retry days later.
    context = models.JSONField(default=dict, blank=True)
    dedup_key = models.CharField(max_length=255, unique=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.TextField(blank=True)
    created_at = models.DateTimeField(default=timezone.now)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["status", "created_at"], name="notif_delivery_status_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.recipient_id}:{self.event_type}:{self.channel}:{self.status}"
