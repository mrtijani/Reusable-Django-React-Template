from __future__ import annotations

import pytest
from django.db import IntegrityError

from domains.accounts.models import User
from domains.notifications import catalogue
from domains.notifications.models import (
    Notification,
    NotificationDelivery,
    NotificationPreference,
)
from domains.organizations.models import Organization

pytestmark = pytest.mark.django_db


def test_a_notification_starts_unread(owner: User, org: Organization) -> None:
    notification = Notification.objects.create(
        recipient=owner,
        organization=org,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        title="Payment failed",
        body="We could not renew Pro.",
        dedup_key="billing.payment_failed:1:sub-1",
    )
    assert notification.read_at is None


def test_organization_is_optional(owner: User) -> None:
    """Account-level events have no org; they must not need a placeholder one."""
    notification = Notification.objects.create(
        recipient=owner,
        category=catalogue.SYSTEM,
        event_type=catalogue.SYSTEM_ANNOUNCEMENT,
        title="Scheduled maintenance",
        dedup_key="system.announcement:1:maint-1",
    )
    assert notification.organization is None


def test_notification_dedup_key_is_unique(owner: User) -> None:
    Notification.objects.create(
        recipient=owner,
        category=catalogue.SYSTEM,
        event_type=catalogue.SYSTEM_ANNOUNCEMENT,
        title="One",
        dedup_key="duplicate-key",
    )
    with pytest.raises(IntegrityError):
        Notification.objects.create(
            recipient=owner,
            category=catalogue.SYSTEM,
            event_type=catalogue.SYSTEM_ANNOUNCEMENT,
            title="Two",
            dedup_key="duplicate-key",
        )


def test_one_preference_row_per_recipient_category_channel(owner: User) -> None:
    NotificationPreference.objects.create(
        recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=False
    )
    with pytest.raises(IntegrityError):
        NotificationPreference.objects.create(
            recipient=owner, category=catalogue.BILLING, channel=catalogue.EMAIL, enabled=True
        )


def test_a_delivery_starts_pending_with_no_attempts(owner: User) -> None:
    delivery = NotificationDelivery.objects.create(
        recipient=owner,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        channel=catalogue.EMAIL,
        subject="Payment failed",
        dedup_key="billing.payment_failed:1:email:sub-1",
    )
    assert delivery.status == NotificationDelivery.Status.PENDING
    assert delivery.attempts == 0
    assert delivery.sent_at is None


def test_delivery_dedup_key_is_unique(owner: User) -> None:
    NotificationDelivery.objects.create(
        recipient=owner,
        category=catalogue.BILLING,
        event_type=catalogue.PAYMENT_FAILED,
        channel=catalogue.EMAIL,
        subject="One",
        dedup_key="same-delivery-key",
    )
    with pytest.raises(IntegrityError):
        NotificationDelivery.objects.create(
            recipient=owner,
            category=catalogue.BILLING,
            event_type=catalogue.PAYMENT_FAILED,
            channel=catalogue.EMAIL,
            subject="Two",
            dedup_key="same-delivery-key",
        )
