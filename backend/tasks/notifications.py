"""Outbound notification delivery, off the request path.

Thin, exactly like tasks/email.py: this module renders and sends. It makes no
decision about WHO is notified or WHETHER they should be — domains/notifications
decided that before the delivery row was ever written.

Rendering lives here rather than in the domain because domains/ may not import
django.template at all (see AGENTS.md and backend/tests/test_architecture.py).
"""

from __future__ import annotations

import datetime as dt
import logging
from typing import Any

from celery import shared_task
from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone

from domains.billing.models import Subscription
from domains.notifications import catalogue
from domains.notifications.models import NotificationDelivery
from integrations.email import get_email_sender
from integrations.notifications import CeleryDeliveryQueue, dispatch_event, org_owner_user

logger = logging.getLogger(__name__)


@shared_task(
    bind=True,
    name="tasks.notifications.deliver_notification",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def deliver_notification(self: Any, delivery_id: int) -> None:
    """Render and send one outbound delivery, recording the outcome on the row.

    `self` is annotated Any for the same reason tasks/email.py does it: celery
    ships no py.typed marker and the bound task type cannot be named honestly.
    """
    delivery = (
        NotificationDelivery.objects.filter(pk=delivery_id).select_related("recipient").first()
    )
    if delivery is None:
        # Not raised: a row that does not exist will not exist on a retry
        # either, so retrying five times over ten minutes accomplishes nothing.
        logger.warning("notification delivery %s no longer exists; nothing to send", delivery_id)
        return

    if delivery.status == NotificationDelivery.Status.SENT:
        # Celery is at-least-once. This is the guard that keeps a redelivered
        # task from mailing the same person twice.
        return

    if delivery.channel != catalogue.EMAIL:
        logger.warning(
            "notification delivery %s has unsupported channel %s", delivery_id, delivery.channel
        )
        return

    # Optimistic compare-and-set claim: two executions of the same delivery
    # (a redelivered task racing the stranded-delivery sweep, or two workers)
    # both read PENDING/attempts=N here. The database serializes the two
    # UPDATEs, so exactly one gets rowcount 1 and proceeds; the other gets 0
    # and returns without ever calling send(). This is what closes the gap the
    # plain status read above cannot: PENDING is also true of a delivery that
    # is already sitting in the broker's queue, about to be sent.
    claimed = NotificationDelivery.objects.filter(
        pk=delivery.pk,
        status=NotificationDelivery.Status.PENDING,
        attempts=delivery.attempts,
    ).update(attempts=delivery.attempts + 1)
    if not claimed:
        return

    try:
        text = render_to_string(f"notifications/email/{delivery.event_type}.txt", delivery.context)
        html = render_to_string(f"notifications/email/{delivery.event_type}.html", delivery.context)
        get_email_sender().send(
            to=delivery.recipient.email,
            subject=delivery.subject,
            body=text,
            html=html,
        )
    except Exception as exc:
        # Record the attempt before re-raising, so a delivery that is failing
        # repeatedly is visible on the row and not only in the log. The claim
        # above already incremented `attempts`, so this must not do it again.
        retries = self.request.retries or 0
        terminal = retries >= self.max_retries
        NotificationDelivery.objects.filter(pk=delivery.pk).update(
            error=str(exc)[:1000],
            status=(
                NotificationDelivery.Status.FAILED
                if terminal
                else NotificationDelivery.Status.PENDING
            ),
        )
        logger.error(
            "notification delivery failed: id=%s event=%s to=%s attempt=%s error=%s",
            delivery.pk,
            delivery.event_type,
            delivery.recipient.email,
            retries,
            exc,
        )
        # Re-raised, never absorbed: this is what marks the task FAILED and lets
        # autoretry fire. Swallowing it would make a mail outage invisible.
        raise

    NotificationDelivery.objects.filter(pk=delivery.pk).update(
        status=NotificationDelivery.Status.SENT,
        sent_at=timezone.now(),
        error="",
    )


@shared_task(
    bind=True,
    name="tasks.notifications.send_renewal_reminders",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def send_renewal_reminders(self: Any) -> None:
    """Remind owners of subscriptions renewing inside the lead window.

    Reads billing state but decides nothing about it, which is why this lives
    here and not in tasks/billing.py.

    Per-subscription failures are caught and logged so one organization's bad
    state cannot abort the batch; a systemic failure (the queryset itself) is
    left to propagate into autoretry, exactly as the billing tasks do.
    """
    now = timezone.now()
    horizon = now + dt.timedelta(days=settings.NOTIFY_RENEWAL_LEAD_DAYS)

    due = Subscription.objects.filter(
        status=Subscription.Status.ACTIVE,
        cancel_at_period_end=False,
        current_period_end__gt=now,
        current_period_end__lte=horizon,
    ).select_related("organization", "plan")

    for subscription in due:
        try:
            _remind_one(subscription=subscription)
        except Exception:
            logger.exception(
                "renewal reminder failed for subscription=%s; continuing batch",
                subscription.pk,
            )


def _remind_one(*, subscription: Subscription) -> None:
    recipient = org_owner_user(subscription.organization)
    if recipient is None:
        return

    period_end = subscription.current_period_end
    # Keyed by the period being renewed INTO, not by the run date: this task
    # runs daily and the window is several days wide, so the same subscription
    # is selected on several consecutive runs and must produce one reminder.
    key = f"{subscription.pk}:{int(period_end.timestamp()) if period_end else 0}"

    dispatch_event(
        event_type=catalogue.RENEWAL_UPCOMING,
        recipients=[recipient],
        title="Your subscription renews soon",
        body=(
            f"Your {subscription.plan.name} subscription renews on {period_end:%d %B %Y}."
            if period_end
            else f"Your {subscription.plan.name} subscription renews soon."
        ),
        data={"plan": subscription.plan.slug, "subscription_id": subscription.pk},
        organization=subscription.organization,
        key=key,
    )


@shared_task(
    bind=True,
    name="tasks.notifications.sweep_stranded_deliveries",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def sweep_stranded_deliveries(self: Any) -> None:
    """Re-enqueue deliveries that were committed but never handed to the broker.

    Safe to run repeatedly: deliver_notification returns immediately when the
    delivery is already SENT, so re-enqueuing a delivery that was in fact queued
    all along costs one no-op task rather than a duplicate email. That is why
    this can sweep on a plain age cutoff without tracking enqueue attempts.

    Only PENDING rows are candidates — SENT and FAILED are terminal, and
    re-enqueuing a FAILED delivery would silently resurrect a message the retry
    policy already gave up on.
    """
    cutoff = timezone.now() - dt.timedelta(minutes=settings.NOTIFY_DELIVERY_STALE_AFTER_MINUTES)
    queue = CeleryDeliveryQueue()

    stranded = NotificationDelivery.objects.filter(
        status=NotificationDelivery.Status.PENDING, created_at__lte=cutoff
    )

    for delivery in stranded:
        try:
            queue.enqueue(delivery_id=delivery.pk)
        except Exception:
            # Per-delivery: logged, does not abort the batch. A systemic failure
            # (the queryset itself) still propagates into autoretry.
            logger.exception(
                "re-enqueue failed for stranded delivery=%s; continuing batch", delivery.pk
            )
