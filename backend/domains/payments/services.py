"""Payments domain services.

Mutators are transactional and take an injected `now` rather than reading the
clock themselves, so tests are deterministic and services stay pure of I/O
side effects beyond the database. `record_payment` and `record_webhook_event`
are idempotent — Paystack (and any future provider) redelivers webhooks and
retries verification, so recording must tolerate being called twice with the
same identity and produce exactly one row.
"""

from __future__ import annotations

import datetime as dt
from typing import TYPE_CHECKING

from django.db import IntegrityError, transaction

from domains.payments import ports
from domains.payments.models import Invoice, Payment, PaymentMethod, WebhookEvent

if TYPE_CHECKING:
    from domains.billing.models import Subscription
    from domains.organizations.models import Organization


@transaction.atomic
def record_payment(
    *,
    organization: Organization,
    subscription: Subscription | None,
    amount: int,
    currency: str,
    purpose: str,
    provider_reference: str,
    status: str,
    failure_reason: str = "",
    now: dt.datetime,
) -> Payment:
    """Create a Payment row, or return the existing one for this reference.

    Locks the matching row (if any) with SELECT ... FOR UPDATE before
    deciding whether to insert, so a caller that observes an existing row
    waits for the writer of that row to commit and returns it unchanged,
    mirroring the row-locking idiom in accounts/tokens.py::consume.

    SELECT ... FOR UPDATE locks nothing when zero rows match, so two
    concurrent *first-time* callers for the same provider_reference — the
    webhook and a synchronous verify call, say — can both observe "not yet
    recorded" and both attempt to insert. The insert therefore happens in a
    nested atomic block and the second writer's IntegrityError (from the
    unique constraint on provider_reference) is caught and turned into a
    re-fetch of the row the first writer created, mirroring
    record_webhook_event's dedup handling below.
    """
    existing = (
        Payment.objects.select_for_update().filter(provider_reference=provider_reference).first()
    )
    if existing is not None:
        return existing

    paid_at = now if status == Payment.Status.SUCCESS else None
    try:
        with transaction.atomic():
            return Payment.objects.create(
                organization=organization,
                subscription=subscription,
                amount=amount,
                currency=currency,
                purpose=purpose,
                provider_reference=provider_reference,
                status=status,
                failure_reason=failure_reason,
                created_at=now,
                paid_at=paid_at,
            )
    except IntegrityError:
        return Payment.objects.get(provider_reference=provider_reference)


@transaction.atomic
def finalize_payment(
    *,
    organization: Organization,
    subscription: Subscription | None,
    amount: int,
    currency: str,
    purpose: str,
    provider_reference: str,
    status: str,
    failure_reason: str = "",
    now: dt.datetime,
) -> Payment:
    """Transition an existing pending Payment to a terminal state, idempotently.

    Unlike record_payment (create-only-idempotent, so a PENDING row it
    already recorded is never mutated), this is the transition path: verify
    and the webhook both call it once a gateway result is known, to move the
    PENDING row CheckoutView recorded into SUCCESS/FAILED, set paid_at, and
    capture failure_reason.

    Locks the matching row (if any) with SELECT ... FOR UPDATE, mirroring
    record_payment:
    - PENDING -> updated to the terminal `status` (paid_at set only when
      status is SUCCESS) and saved; returned.
    - Already terminal (SUCCESS/FAILED/REFUNDED) -> returned UNCHANGED, so a
      replay/second verify can never flip or re-time an already-settled
      payment.
    - Absent -> created directly in the terminal state, so a webhook that
      arrives before any pending row still records correctly. The insert is
      guarded by the same nested-atomic + IntegrityError re-fetch pattern as
      record_payment/record_webhook_event, so a concurrent insert for the
      same reference returns the existing row instead of raising.
    """
    existing = (
        Payment.objects.select_for_update().filter(provider_reference=provider_reference).first()
    )
    if existing is not None:
        if existing.status != Payment.Status.PENDING:
            return existing
        existing.status = status
        existing.paid_at = now if status == Payment.Status.SUCCESS else None
        existing.failure_reason = failure_reason
        existing.save(update_fields=["status", "paid_at", "failure_reason"])
        return existing

    paid_at = now if status == Payment.Status.SUCCESS else None
    try:
        with transaction.atomic():
            return Payment.objects.create(
                organization=organization,
                subscription=subscription,
                amount=amount,
                currency=currency,
                purpose=purpose,
                provider_reference=provider_reference,
                status=status,
                failure_reason=failure_reason,
                created_at=now,
                paid_at=paid_at,
            )
    except IntegrityError:
        return Payment.objects.get(provider_reference=provider_reference)


@transaction.atomic
def save_authorization(
    *, organization: Organization, result: ports.ChargeResult, now: dt.datetime
) -> PaymentMethod:
    """Store a reusable card authorization as the organization's default."""
    PaymentMethod.objects.filter(organization=organization, is_default=True).update(
        is_default=False
    )
    return PaymentMethod.objects.create(
        organization=organization,
        authorization_code=result.authorization_code,
        customer_code=result.customer_code,
        last4=result.last4,
        card_type=result.card_type,
        exp_month=result.exp_month,
        exp_year=result.exp_year,
        is_default=True,
        created_at=now,
    )


def default_payment_method(*, organization: Organization) -> PaymentMethod | None:
    return PaymentMethod.objects.filter(organization=organization, is_default=True).first()


@transaction.atomic
def create_invoice(
    *,
    organization: Organization,
    subscription: Subscription | None,
    payment: Payment,
    period_start: dt.datetime | None,
    period_end: dt.datetime | None,
    line_items: list,
    now: dt.datetime,
) -> Invoice:
    """Create the one Invoice for `payment`, or return the existing one.

    Keyed on `payment` (one invoice per payment) via get_or_create rather than
    relying on the incidental uniqueness of the generated `number` — a
    concurrent second call for the same payment (activate_from_charge racing
    across webhook/verify/reconcile) must not mint a second invoice, and the
    `number` scheme is a product-level formatting choice that must not be
    load-bearing for idempotency (it can collide across a month boundary or
    change entirely). A repeat call returns the original row unchanged: the
    defaults below only apply on the create path.
    """
    invoice, _ = Invoice.objects.get_or_create(
        payment=payment,
        defaults={
            "organization": organization,
            "subscription": subscription,
            "number": f"INV-{now:%Y%m}-{payment.pk:08d}",
            "amount": payment.amount,
            "currency": payment.currency,
            "period_start": period_start,
            "period_end": period_end,
            "line_items": line_items,
            "issued_at": now,
        },
    )
    return invoice


@transaction.atomic
def record_webhook_event(
    *, provider: str, event_id: str, event_type: str, payload: dict, now: dt.datetime
) -> tuple[WebhookEvent, bool]:
    """Record a webhook delivery once; a replay returns the original row.

    The insert happens inside a nested atomic block so that a duplicate
    (provider, event_id) — which raises IntegrityError against the unique
    constraint — rolls back only that inner savepoint, not any outer
    transaction the caller may be inside. Without the nested block, Django
    marks the whole outer transaction as broken once IntegrityError is
    raised, and the subsequent lookup would fail too.
    """
    try:
        with transaction.atomic():
            event = WebhookEvent.objects.create(
                provider=provider,
                event_id=event_id,
                event_type=event_type,
                payload=payload,
                received_at=now,
            )
        return event, True
    except IntegrityError:
        return WebhookEvent.objects.get(provider=provider, event_id=event_id), False
