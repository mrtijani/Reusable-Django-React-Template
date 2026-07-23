"""Recurring billing: renewal charges, trial conversion, expiry, reconciliation.

These tasks are deliberately thin, exactly like tasks/email.py: each one
resolves the gateway/domain services and orchestrates a queryset walk. No
business rule about what a renewal *means*, what makes a subscription
expired, or how a failed charge is handled lives here — that is entirely
domains.billing.services and domains.payments.services. This module's own
job is limited to:

- injecting `get_payment_gateway()` (the vendor boundary; domains/ never
  imports it) and `timezone.now()` (the domain services take `now` as a
  parameter rather than reading the clock themselves, so they stay pure and
  testable — this is the delivery layer supplying it, same as every API view
  in api/v1/billing/views.py),
- building a deterministic, idempotent `provider_reference` for each charge,
- and translating a gateway result into the correct domain service call.

Two error-handling levels, on purpose:
- Per-subscription: caught, logged, and does NOT abort the batch. One
  organization's bad state (missing plan data, an unexpected exception) must
  not stop every other subscription in the same run from being renewed/
  expired/reconciled.
- Per-task: nothing at the top level swallows an exception that led to the
  loop never running at all (e.g. the queryset call itself, or a gateway
  construction failure) — @shared_task's autoretry_for + the absence of any
  try/except wrapping the loop itself means a systemic failure still
  propagates, gets logged by Celery, and is retried, mirroring send_email_task
  in tasks/email.py. Swallowing everything unconditionally would make a
  broken billing run invisible, exactly the failure mode AGENTS.md's
  "Celery failures must be recorded and observable" rule exists to prevent.
"""

from __future__ import annotations

import datetime as dt
import logging

from celery import shared_task
from django.conf import settings
from django.utils import timezone

from domains.billing import services as billing_services
from domains.billing.models import Subscription
from domains.organizations.models import Membership
from domains.organizations.services import OWNER
from domains.payments import services as payments_services
from domains.payments.models import Payment
from integrations.email.queued import QueuedEmailSender
from integrations.paystack import get_payment_gateway

logger = logging.getLogger(__name__)

# Payments left PENDING longer than this are stale enough to be worth an
# out-of-band re-check against the gateway: the checkout redirect or webhook
# that would normally settle them may simply never have arrived.
RECONCILE_PENDING_AFTER_MINUTES = 30


def _org_owner_email(organization) -> str:  # type: ignore[no-untyped-def]
    """Best-effort recipient for a billing notification.

    Mirrors api.v1.billing.webhook._org_owner_email: a scheduled task has no
    authenticated caller to address, so it reaches for the organization's
    owner membership instead. Missing entirely is tolerated — the email is a
    nicety, not part of the billing state machine.
    """
    membership = (
        Membership.objects.filter(
            organization=organization, role__name=OWNER, status=Membership.Status.ACTIVE
        )
        .select_related("user")
        .first()
    )
    return membership.user.email if membership else ""


def _renewal_reference(*, subscription: Subscription, period_end: dt.datetime) -> str:
    """A provider_reference that is the same across re-runs of the same due period.

    Deterministic (subscription id + the period_end being renewed away from),
    not random: a beat task can be re-run (retry, overlapping schedule, a
    second worker) for the same due subscription before its period actually
    advances, and record_payment/finalize_payment key off this string to stay
    idempotent — a random suffix (uuid4, secrets.token_urlsafe, wall-clock
    time) would defeat that by minting a fresh Payment row every retry.
    """
    epoch = int(period_end.timestamp())
    return f"renew_{subscription.pk}_{epoch}"


def _trial_reference(*, subscription: Subscription, trial_end: dt.datetime) -> str:
    """Deterministic reference for the trial-conversion charge, same reasoning as above."""
    epoch = int(trial_end.timestamp())
    return f"trial_{subscription.pk}_{epoch}"


@shared_task(
    bind=True,
    name="tasks.billing.renew_due_subscriptions",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def renew_due_subscriptions(self) -> None:  # type: ignore[no-untyped-def]
    """Charge every ACTIVE subscription whose current period has ended.

    A subscription flagged cancel_at_period_end is NOT charged — it is
    finalized as the cancellation it already scheduled. Everything else is
    charged against the org's default PaymentMethod; no default method is
    treated the same as a declined charge (there is nothing to bill against).
    """
    now = timezone.now()
    gateway = get_payment_gateway()

    for subscription in billing_services.subscriptions_due_for_renewal(now=now):
        try:
            _renew_one(subscription=subscription, now=now, gateway=gateway)
        except Exception:
            logger.exception(
                "renewal processing failed for subscription=%s; continuing batch",
                subscription.pk,
            )


def _renew_one(*, subscription: Subscription, now: dt.datetime, gateway) -> None:  # type: ignore[no-untyped-def]
    organization = subscription.organization
    period_end = subscription.current_period_end or now

    if subscription.cancel_at_period_end:
        billing_services.finalize_scheduled_cancellation(subscription=subscription, now=now)
        return

    reference = _renewal_reference(subscription=subscription, period_end=period_end)
    method = payments_services.default_payment_method(organization=organization)
    amount = subscription.plan.amount
    currency = subscription.plan.currency

    if method is None:
        payments_services.record_payment(
            organization=organization,
            subscription=subscription,
            amount=amount,
            currency=currency,
            purpose=Payment.Purpose.RENEWAL,
            provider_reference=reference,
            status=Payment.Status.FAILED,
            failure_reason="no default payment method",
            now=now,
        )
        billing_services.charge_failed(
            subscription=subscription, now=now, grace_days=settings.BILLING_GRACE_DAYS
        )
        _notify_payment_failed(organization=organization, subscription=subscription)
        return

    result = gateway.charge_authorization(
        amount=amount,
        currency=currency,
        email=_org_owner_email(organization),
        authorization_code=method.authorization_code,
        reference=reference,
    )

    if result.success:
        payments_services.finalize_payment(
            organization=organization,
            subscription=subscription,
            amount=amount,
            currency=currency,
            purpose=Payment.Purpose.RENEWAL,
            provider_reference=reference,
            status=Payment.Status.SUCCESS,
            now=now,
        )
        billing_services.renew_success(subscription=subscription, now=now)
        _notify_renewal_success(organization=organization, subscription=subscription)
    else:
        payments_services.record_payment(
            organization=organization,
            subscription=subscription,
            amount=amount,
            currency=currency,
            purpose=Payment.Purpose.RENEWAL,
            provider_reference=reference,
            status=Payment.Status.FAILED,
            failure_reason=result.failure_reason,
            now=now,
        )
        billing_services.charge_failed(
            subscription=subscription, now=now, grace_days=settings.BILLING_GRACE_DAYS
        )
        _notify_payment_failed(organization=organization, subscription=subscription)


def _notify_renewal_success(*, organization, subscription: Subscription) -> None:  # type: ignore[no-untyped-def]
    to = _org_owner_email(organization)
    if to:
        QueuedEmailSender().send(
            to=to,
            subject="Payment received",
            body=f"Your renewal for {subscription.plan.name} was successful.",
        )


def _notify_payment_failed(*, organization, subscription: Subscription) -> None:  # type: ignore[no-untyped-def]
    to = _org_owner_email(organization)
    if to:
        QueuedEmailSender().send(
            to=to,
            subject="Payment failed",
            body=f"We could not renew {subscription.plan.name}. Please update your payment method.",
        )


@shared_task(
    bind=True,
    name="tasks.billing.end_trials",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def end_trials(self) -> None:  # type: ignore[no-untyped-def]
    """Convert every TRIALING subscription whose trial has run out.

    Charges the authorization saved during checkout's card-verification hold;
    success activates the subscription for its first real billing period,
    failure starts the same grace window a renewal failure would.
    """
    now = timezone.now()
    gateway = get_payment_gateway()

    for subscription in billing_services.subscriptions_with_trial_ended(now=now):
        try:
            _end_trial_one(subscription=subscription, now=now, gateway=gateway)
        except Exception:
            logger.exception(
                "trial conversion failed for subscription=%s; continuing batch", subscription.pk
            )


def _end_trial_one(*, subscription: Subscription, now: dt.datetime, gateway) -> None:  # type: ignore[no-untyped-def]
    organization = subscription.organization
    trial_end = subscription.trial_end or now
    reference = _trial_reference(subscription=subscription, trial_end=trial_end)
    amount = subscription.plan.amount
    currency = subscription.plan.currency

    method = payments_services.default_payment_method(organization=organization)
    if method is None:
        payments_services.record_payment(
            organization=organization,
            subscription=subscription,
            amount=amount,
            currency=currency,
            purpose=Payment.Purpose.INITIAL,
            provider_reference=reference,
            status=Payment.Status.FAILED,
            failure_reason="no default payment method",
            now=now,
        )
        billing_services.charge_failed(
            subscription=subscription, now=now, grace_days=settings.BILLING_GRACE_DAYS
        )
        _notify_payment_failed(organization=organization, subscription=subscription)
        return

    result = gateway.charge_authorization(
        amount=amount,
        currency=currency,
        email=_org_owner_email(organization),
        authorization_code=method.authorization_code,
        reference=reference,
    )

    if result.success:
        payments_services.finalize_payment(
            organization=organization,
            subscription=subscription,
            amount=amount,
            currency=currency,
            purpose=Payment.Purpose.INITIAL,
            provider_reference=reference,
            status=Payment.Status.SUCCESS,
            now=now,
        )
        billing_services.activate_from_charge(subscription=subscription, now=now)
        _notify_renewal_success(organization=organization, subscription=subscription)
    else:
        payments_services.record_payment(
            organization=organization,
            subscription=subscription,
            amount=amount,
            currency=currency,
            purpose=Payment.Purpose.INITIAL,
            provider_reference=reference,
            status=Payment.Status.FAILED,
            failure_reason=result.failure_reason,
            now=now,
        )
        billing_services.charge_failed(
            subscription=subscription, now=now, grace_days=settings.BILLING_GRACE_DAYS
        )
        _notify_payment_failed(organization=organization, subscription=subscription)


@shared_task(
    bind=True,
    name="tasks.billing.expire_past_due_subscriptions",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def expire_past_due_subscriptions(self) -> None:  # type: ignore[no-untyped-def]
    """Terminally expire every PAST_DUE subscription whose grace period has run out."""
    now = timezone.now()

    for subscription in billing_services.subscriptions_in_expired_grace(now=now):
        try:
            billing_services.expire(subscription=subscription, now=now)
        except Exception:
            logger.exception("expiry failed for subscription=%s; continuing batch", subscription.pk)


@shared_task(
    bind=True,
    name="tasks.billing.reconcile_pending_payments",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=5,
)
def reconcile_pending_payments(self) -> None:  # type: ignore[no-untyped-def]
    """Re-verify PENDING payments old enough that their settling callback may
    never have arrived (a closed checkout tab, a dropped webhook)."""
    now = timezone.now()
    cutoff = now - dt.timedelta(minutes=RECONCILE_PENDING_AFTER_MINUTES)
    gateway = get_payment_gateway()

    stale = Payment.objects.filter(status=Payment.Status.PENDING, created_at__lte=cutoff)
    for payment in stale:
        try:
            _reconcile_one(payment=payment, now=now, gateway=gateway)
        except Exception:
            logger.exception("reconciliation failed for payment=%s; continuing batch", payment.pk)


def _reconcile_one(*, payment: Payment, now: dt.datetime, gateway) -> None:  # type: ignore[no-untyped-def]
    result = gateway.verify_transaction(reference=payment.provider_reference)
    status = Payment.Status.SUCCESS if result.success else Payment.Status.FAILED
    payments_services.finalize_payment(
        organization=payment.organization,
        subscription=payment.subscription,
        amount=payment.amount,
        currency=payment.currency,
        purpose=payment.purpose,
        provider_reference=payment.provider_reference,
        status=status,
        failure_reason=result.failure_reason,
        now=now,
    )
