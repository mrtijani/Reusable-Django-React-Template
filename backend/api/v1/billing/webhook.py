"""The Paystack webhook: the source of truth for a charge's outcome.

Paystack calls this endpoint out-of-band, redundant with the synchronous
VerifyView redirect callback — either may arrive first, or the browser tab
may close before verify ever runs. Because of that redundancy, this view
reuses the exact same idempotent domains.payments services VerifyView calls
(finalize_payment, save_authorization, create_invoice) and the same
INCOMPLETE-only guard before domains.billing.services.activate_from_charge,
so whichever of the two arrives second is a no-op: no second payment, no
second activation, no second invoice, no second email.

Not a CsrfProtectedAPIView: Paystack sends no session cookie and no CSRF
token, so CSRF protection is meaningless here and would only reject every
delivery. Authenticity instead comes entirely from the HMAC-SHA512 signature
in X-Paystack-Signature, verified against the raw request body BEFORE DRF
parses it — parsing first and re-serializing to verify would let a body that
round-trips differently than what Paystack signed slip past.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import logging

from django.utils import timezone
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from api.v1.errors import CodedAPIException
from domains.billing import services as billing_services
from domains.billing.models import Subscription
from domains.notifications import catalogue as notification_catalogue
from domains.organizations.models import Membership, Organization
from domains.organizations.services import OWNER
from domains.payments import services as payments_services
from domains.payments.models import Payment
from domains.payments.ports import ChargeResult
from integrations.notifications import dispatch_event, org_owner_user
from integrations.paystack import get_payment_gateway

logger = logging.getLogger(__name__)


class InvalidWebhookSignatureError(CodedAPIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "The webhook signature could not be verified."
    default_code = "invalid_webhook_signature"


class MalformedWebhookPayloadError(CodedAPIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "The webhook payload could not be parsed."
    default_code = "malformed_webhook_payload"


class PaystackWebhookView(APIView):
    """Verify, dedup, and dispatch a single Paystack webhook delivery.

    Always answers 200 once the delivery is authentic and parseable — for a
    duplicate, an unknown event type, or a successfully handled event alike
    — so Paystack does not retry a delivery this endpoint has already
    recorded. Only a bad signature or an unparseable body is rejected with a
    4xx, which IS worth a Paystack retry (or investigation).
    """

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []

    def post(self, request: Request) -> Response:
        raw_body: bytes = request.body
        signature = request.META.get("HTTP_X_PAYSTACK_SIGNATURE", "")
        gateway = get_payment_gateway()
        if not signature or not gateway.verify_webhook_signature(
            raw_body=raw_body, signature=signature
        ):
            raise InvalidWebhookSignatureError

        try:
            payload = json.loads(raw_body)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise MalformedWebhookPayloadError from exc

        event_type = payload.get("event", "") if isinstance(payload, dict) else ""
        data = payload.get("data") if isinstance(payload, dict) else None
        if not isinstance(data, dict):
            data = {}
        event_id = str(data["id"]) if "id" in data else hashlib.sha256(raw_body).hexdigest()

        now = timezone.now()
        event, created = payments_services.record_webhook_event(
            provider="paystack",
            event_id=event_id,
            event_type=event_type,
            payload=payload,
            now=now,
        )
        if not created:
            # Replay of a delivery we already recorded and handled: a no-op.
            return Response(status=status.HTTP_200_OK)

        if event_type == "charge.success":
            _handle_charge_success(data=data, now=now)
        elif event_type in ("charge.failed", "invoice.payment_failed"):
            _handle_charge_failed(data=data, now=now)
        # Any other event type is stored above and otherwise ignored.

        event.processed_at = timezone.now()
        event.save(update_fields=["processed_at"])
        return Response(status=status.HTTP_200_OK)


def _resolve_subscription(metadata: dict) -> Subscription | None:
    """Look up the webhook's correlated subscription, never raising.

    `subscription_id` comes from provider-formatted / attacker-influenced
    webhook metadata, so it may be missing, empty, or non-numeric. Any value
    that cannot be resolved to a real subscription is treated identically to
    an absent one — resolved as `None` — rather than raising ValueError/
    TypeError out of `filter(pk=...)`, which would surface as an unenveloped
    500 and, worse, get permanently dropped on Paystack's retry once the
    WebhookEvent row is already recorded as handled.
    """
    subscription_id = metadata.get("subscription_id") if isinstance(metadata, dict) else None
    if subscription_id is None:
        return None
    try:
        return (
            Subscription.objects.filter(pk=subscription_id)
            .select_related("organization", "plan")
            .first()
        )
    except (ValueError, TypeError):
        return None


def _handle_charge_success(*, data: dict, now: dt.datetime) -> None:
    reference = data.get("reference", "")
    amount = data.get("amount", 0)
    metadata = data.get("metadata") or {}

    subscription = _resolve_subscription(metadata)
    if subscription is None:
        # No correlatable subscription — nothing more can be attributed, but
        # the delivery is still recorded (above) so Paystack is not retried.
        logger.warning("charge.success webhook with no resolvable subscription: ref=%s", reference)
        return
    organization = subscription.organization

    auth = data.get("authorization") or {}
    customer = data.get("customer") or {}
    result = ChargeResult(
        success=True,
        reference=reference,
        amount=amount,
        authorization_code=auth.get("authorization_code", ""),
        customer_code=customer.get("customer_code", ""),
        last4=auth.get("last4", ""),
        card_type=auth.get("card_type", ""),
        exp_month=auth.get("exp_month", ""),
        exp_year=auth.get("exp_year", ""),
        failure_reason="",
    )
    payments_services.save_authorization(organization=organization, result=result, now=now)

    payment = payments_services.finalize_payment(
        organization=organization,
        subscription=subscription,
        amount=amount,
        currency=subscription.plan.currency,
        purpose=Payment.Purpose.INITIAL,
        provider_reference=reference,
        status=Payment.Status.SUCCESS,
        now=now,
    )

    if subscription.status == Subscription.Status.INCOMPLETE:
        subscription = billing_services.activate_from_charge(subscription=subscription, now=now)
        payments_services.create_invoice(
            organization=organization,
            subscription=subscription,
            payment=payment,
            period_start=subscription.current_period_start,
            period_end=subscription.current_period_end,
            line_items=[{"description": subscription.plan.name, "amount": payment.amount}],
            now=now,
        )
        recipient = org_owner_user(organization)
        if recipient is not None:
            dispatch_event(
                event_type=notification_catalogue.PAYMENT_RECEIVED,
                recipients=[recipient],
                title="Payment received",
                body=f"Your payment for {subscription.plan.name} was successful.",
                data={"plan": subscription.plan.slug, "subscription_id": subscription.pk},
                organization=organization,
                key=f"{subscription.pk}:{payment.provider_reference}",
            )


def _handle_charge_failed(*, data: dict, now: dt.datetime) -> None:
    reference = data.get("reference", "")
    amount = data.get("amount", 0)
    metadata = data.get("metadata") or {}

    subscription = _resolve_subscription(metadata)
    if subscription is None:
        logger.warning("charge failure webhook with no resolvable subscription: ref=%s", reference)
        return

    failure_reason = data.get("gateway_response", "") or "failed"
    payments_services.finalize_payment(
        organization=subscription.organization,
        subscription=subscription,
        amount=amount,
        currency=subscription.plan.currency,
        purpose=Payment.Purpose.INITIAL,
        provider_reference=reference,
        status=Payment.Status.FAILED,
        failure_reason=failure_reason,
        now=now,
    )


def _org_owner_email(organization: Organization) -> str:
    """Best-effort recipient for the payment-received email.

    The webhook has no authenticated caller to address (unlike VerifyView,
    which emails the request's own user), so this reaches for the
    organization's owner membership instead. Missing entirely is tolerated —
    the email is a nicety, not part of the idempotency contract.
    """
    membership = (
        Membership.objects.filter(
            organization=organization, role__name=OWNER, status=Membership.Status.ACTIVE
        )
        .select_related("user")
        .first()
    )
    return membership.user.email if membership else ""
