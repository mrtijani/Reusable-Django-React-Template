"""Billing delivery: the read endpoints plus the four billing.manage writes.

Views orchestrate: they resolve the organization the permission class already
authorized, call a domain service, and shape the result. There is no `if`
here expressing a business rule — entitlement resolution and the free-tier
fallback both live in domains.billing.services, and this layer only calls it.

`PlanListView` is the one endpoint here that is not org-scoped: it is the
public catalogue a pricing page renders before anyone has signed in, so it is
AllowAny and lives under the flat `/api/v1/billing/` prefix rather than
`/api/v1/orgs/<slug>/billing/`. Every other view here is reached under an
organization's slug and reuses HasOrgPermission + get_organization exactly as
api/v1/orgs/views.py does, which is what makes a foreign org 404 instead of
403 "for free" — see api/v1/permissions.py.

The four write views (checkout/verify/change/cancel) compose the billing and
payments domains with the gateway injected at the delivery edge, exactly as
api/v1/orgs/views.py::MemberInviteView injects its own delivery-layer sender:
the amount charged is always read off the Plan (or
settings.BILLING_CARD_AUTH_AMOUNT for a trial's card-auth hold) server-side,
never taken from the request body — the client sends a plan *slug*, never an
amount.

Verify's idempotency relies on two guards, not one: domains.payments.services
.finalize_payment is idempotent on provider_reference (it transitions a
PENDING row to the terminal status exactly once — a second call for a
reference that has already settled returns that row unchanged rather than
re-timing or flipping it), and the subscription's own status is checked
before activate_from_charge runs (only fired while still INCOMPLETE), so a
second verify call — or one that loses a race with the webhook — never
re-activates or double-invoices an already-active subscription.
"""

from __future__ import annotations

import secrets
from typing import cast

from django.conf import settings
from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from api.v1.csrf import CsrfProtectedAPIView, CsrfProtectedGenericAPIView
from api.v1.permissions import HasOrgPermission, get_organization
from domains.access import catalogue as access_catalogue
from domains.accounts.models import User
from domains.billing import catalogue as billing_catalogue
from domains.billing import errors as billing_errors
from domains.billing import services as billing_services
from domains.billing.models import Plan, Subscription
from domains.notifications import catalogue as notification_catalogue
from domains.organizations.models import Organization
from domains.payments import services as payments_services
from domains.payments.models import Invoice, Payment
from integrations.notifications import dispatch_event, org_owner_user
from integrations.paystack import get_payment_gateway

from .exceptions import (
    AlreadySubscribedError,
    ChargeFailedError,
    NoActiveSubscriptionError,
    NoPaymentMethodError,
    SamePlanError,
)
from .serializers import (
    CancelSerializer,
    ChangePlanSerializer,
    CheckoutResponseSerializer,
    CheckoutSerializer,
    InvoiceSerializer,
    PaymentSerializer,
    PlanSerializer,
    SubscriptionSerializer,
    SubscriptionSnapshotSerializer,
    VerifyResultSerializer,
)


def _plan_payload(plan: Plan) -> dict[str, object]:
    return {
        "id": plan.pk,
        "group": plan.group,
        "slug": plan.slug,
        "name": plan.name,
        "description": plan.description,
        "interval": plan.interval,
        "amount": plan.amount,
        "currency": plan.currency,
        "trial_days": plan.trial_days,
        "entitlements": [
            {"key": row.key, "value": billing_catalogue.coerce(row.key, row.value)}
            for row in plan.entitlements.all()
        ],
    }


def _plan_summary(plan: Plan) -> dict[str, object]:
    return {
        "id": plan.pk,
        "slug": plan.slug,
        "name": plan.name,
        "interval": plan.interval,
        "amount": plan.amount,
        "currency": plan.currency,
    }


def _subscription_payload(subscription: Subscription) -> dict[str, object]:
    return {
        "id": subscription.pk,
        "status": subscription.status,
        "plan": _plan_summary(subscription.plan),
        "current_period_start": subscription.current_period_start,
        "current_period_end": subscription.current_period_end,
        "trial_end": subscription.trial_end,
        "cancel_at_period_end": subscription.cancel_at_period_end,
        "canceled_at": subscription.canceled_at,
        "grace_until": subscription.grace_until,
        "created_at": subscription.created_at,
        "updated_at": subscription.updated_at,
    }


def _entitlement_snapshot(organization: Organization) -> dict[str, object]:
    return {
        key: billing_services.resolve_entitlement(organization=organization, key=key)
        for key in sorted(billing_catalogue.ALL)
    }


def _payment_payload(payment: Payment) -> dict[str, object]:
    return {
        "id": payment.pk,
        "amount": payment.amount,
        "currency": payment.currency,
        "status": payment.status,
        "purpose": payment.purpose,
        "provider": payment.provider,
        "provider_reference": payment.provider_reference,
        "failure_reason": payment.failure_reason,
        "created_at": payment.created_at,
        "paid_at": payment.paid_at,
    }


def _invoice_payload(invoice: Invoice) -> dict[str, object]:
    return {
        "id": invoice.pk,
        "number": invoice.number,
        "amount": invoice.amount,
        "currency": invoice.currency,
        "period_start": invoice.period_start,
        "period_end": invoice.period_end,
        "line_items": invoice.line_items,
        "issued_at": invoice.issued_at,
    }


def _caller(request: Request) -> User:
    """Narrow request.user to the concrete model the domain is typed against.

    Safe wherever it is called: every view here requires authentication, so an
    AnonymousUser has already been turned into a 401 by the permission layer.
    """
    return cast(User, request.user)


def _plan_by_slug(plan_slug: str) -> Plan:
    plan = Plan.objects.filter(slug=plan_slug, is_active=True).first()
    if plan is None:
        raise NotFound("Plan not found.")
    return plan


def _own_invoice(organization: Organization, invoice_id: int) -> Invoice:
    """Fetch an invoice, 404ing if it belongs to another organization.

    404 rather than 403 for the same reason a foreign organization is 404: a
    distinguishable response would confirm that some other tenant owns that id.
    """
    invoice = Invoice.objects.filter(organization=organization, pk=invoice_id).first()
    if invoice is None:
        raise NotFound("Invoice not found.")
    return invoice


class PlanListView(CsrfProtectedGenericAPIView):
    """The public plan catalogue. Not org-scoped: a pricing page renders this
    before anyone is signed in, let alone a member of an organization."""

    permission_classes = [AllowAny]
    serializer_class = PlanSerializer

    def get(self, request: Request) -> Response:
        plans = Plan.objects.filter(is_active=True, is_public=True).prefetch_related("entitlements")
        page = self.paginate_queryset(plans)
        assert page is not None  # pagination is configured project-wide
        payload = [_plan_payload(plan) for plan in page]
        return self.get_paginated_response(PlanSerializer(payload, many=True).data)


class SubscriptionView(CsrfProtectedAPIView):
    """The org's current subscription (or None) plus its entitlement snapshot.

    The snapshot is built by calling resolve_entitlement over every key in the
    catalogue rather than reading it off the subscription's plan directly, so
    an org with no subscription at all still gets a definitive answer — the
    free-tier defaults domains.billing.catalogue declares.
    """

    permission_classes = [HasOrgPermission(access_catalogue.BILLING_VIEW)]

    @extend_schema(responses=SubscriptionSnapshotSerializer)
    def get(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        subscription = billing_services.current_subscription(organization=organization)
        payload = {
            "subscription": _subscription_payload(subscription) if subscription else None,
            "entitlements": _entitlement_snapshot(organization),
        }
        return Response(SubscriptionSnapshotSerializer(payload).data)


class PaymentListView(CsrfProtectedGenericAPIView):
    permission_classes = [HasOrgPermission(access_catalogue.BILLING_VIEW)]
    serializer_class = PaymentSerializer

    def get(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        payments = Payment.objects.filter(organization=organization)
        page = self.paginate_queryset(payments)
        assert page is not None  # pagination is configured project-wide
        payload = [_payment_payload(payment) for payment in page]
        return self.get_paginated_response(PaymentSerializer(payload, many=True).data)


class InvoiceListView(CsrfProtectedGenericAPIView):
    permission_classes = [HasOrgPermission(access_catalogue.BILLING_VIEW)]
    serializer_class = InvoiceSerializer

    def get(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        invoices = Invoice.objects.filter(organization=organization)
        page = self.paginate_queryset(invoices)
        assert page is not None  # pagination is configured project-wide
        payload = [_invoice_payload(invoice) for invoice in page]
        return self.get_paginated_response(InvoiceSerializer(payload, many=True).data)


class InvoiceDetailView(CsrfProtectedAPIView):
    permission_classes = [HasOrgPermission(access_catalogue.BILLING_VIEW)]

    @extend_schema(responses=InvoiceSerializer)
    def get(self, request: Request, slug: str, invoice_id: int) -> Response:
        organization = get_organization(request)
        invoice = _own_invoice(organization, invoice_id)
        return Response(InvoiceSerializer(_invoice_payload(invoice)).data)


class CheckoutView(CsrfProtectedAPIView):
    """Begin a subscription: create it, then start a gateway transaction for it.

    The amount charged is server-computed from the Plan the subscription now
    holds — the plan's price, or settings.BILLING_CARD_AUTH_AMOUNT when
    start_checkout put the subscription into TRIALING (a card-verification
    hold, not the plan's price, since nothing is owed during a trial). The
    client sends only a plan slug; it never gets to name a number.
    """

    permission_classes = [HasOrgPermission(access_catalogue.BILLING_MANAGE)]

    @extend_schema(request=CheckoutSerializer, responses=CheckoutResponseSerializer)
    def post(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        form = CheckoutSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        plan = _plan_by_slug(form.validated_data["plan_slug"])
        now = timezone.now()

        try:
            subscription = billing_services.start_checkout(
                organization=organization, plan=plan, now=now
            )
        except billing_errors.AlreadySubscribed as exc:
            raise AlreadySubscribedError from exc

        amount = (
            settings.BILLING_CARD_AUTH_AMOUNT
            if subscription.status == Subscription.Status.TRIALING
            else plan.amount
        )
        reference = f"chk_{subscription.pk}_{secrets.token_urlsafe(12)}"
        gateway = get_payment_gateway()
        initialized = gateway.initialize_transaction(
            amount=amount,
            currency=plan.currency,
            email=_caller(request).email,
            reference=reference,
            metadata={"organization_id": organization.pk, "subscription_id": subscription.pk},
        )
        payments_services.record_payment(
            organization=organization,
            subscription=subscription,
            amount=amount,
            currency=plan.currency,
            purpose=Payment.Purpose.INITIAL,
            provider_reference=initialized.reference,
            status=Payment.Status.PENDING,
            now=now,
        )

        payload = {
            "authorization_url": initialized.authorization_url,
            "reference": initialized.reference,
        }
        return Response(CheckoutResponseSerializer(payload).data)


class VerifyView(CsrfProtectedAPIView):
    """Confirm a gateway transaction and, the first time, apply its effect.

    Idempotent by construction: finalize_payment transitions the PENDING row
    CheckoutView recorded to a terminal status exactly once — a replayed
    callback, or a verify call that lost a race with the webhook, both land
    on the same already-settled row and get it back unchanged — and
    activate_from_charge only ever runs while the subscription is still
    INCOMPLETE — so a subscription the webhook already activated is left
    exactly as it is, not re-activated or re-invoiced.
    """

    permission_classes = [HasOrgPermission(access_catalogue.BILLING_MANAGE)]

    @extend_schema(responses=VerifyResultSerializer)
    def get(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        reference = request.query_params.get("reference", "")
        payment = Payment.objects.filter(
            organization=organization, provider_reference=reference
        ).first()
        if payment is None:
            raise NotFound("Payment not found.")

        now = timezone.now()
        gateway = get_payment_gateway()
        result = gateway.verify_transaction(reference=reference)

        if not result.success:
            payments_services.finalize_payment(
                organization=organization,
                subscription=payment.subscription,
                amount=payment.amount,
                currency=payment.currency,
                purpose=payment.purpose,
                provider_reference=reference,
                status=Payment.Status.FAILED,
                failure_reason=result.failure_reason,
                now=now,
            )
            return Response(VerifyResultSerializer({"status": Payment.Status.FAILED}).data)

        payments_services.save_authorization(organization=organization, result=result, now=now)
        payment = payments_services.finalize_payment(
            organization=organization,
            subscription=payment.subscription,
            amount=payment.amount,
            currency=payment.currency,
            purpose=payment.purpose,
            provider_reference=reference,
            status=Payment.Status.SUCCESS,
            now=now,
        )

        subscription = payment.subscription
        if subscription is not None and subscription.status == Subscription.Status.INCOMPLETE:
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
                    # Identical to webhook.py's key: the verify and webhook paths
                    # race for the same charge, so they must dedup against EACH
                    # OTHER rather than relying solely on the INCOMPLETE guard.
                    key=f"{subscription.pk}:{payment.provider_reference}",
                )

        status_label = subscription.status if subscription is not None else Payment.Status.SUCCESS
        return Response(VerifyResultSerializer({"status": status_label}).data)


class ChangePlanView(CsrfProtectedAPIView):
    """Switch the org's plan, charging a prorated upgrade BEFORE applying it.

    plan_change_preview decides whether the switch is an immediate prorated
    upgrade or a scheduled downgrade and, for an upgrade, returns the charge
    in integer minor units, without mutating the subscription. For an
    upgrade with a nonzero charge, this view collects it first — against the
    org's saved default payment method — and only calls change_plan (the
    actual mutation) once the charge is confirmed to have succeeded, so a
    declined card never leaves the org upgraded on a bare 200. A downgrade,
    or an upgrade whose proration charge is zero, applies immediately since
    nothing is owed.
    """

    permission_classes = [HasOrgPermission(access_catalogue.BILLING_MANAGE)]

    @extend_schema(request=ChangePlanSerializer, responses=SubscriptionSerializer)
    def post(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        form = ChangePlanSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        new_plan = _plan_by_slug(form.validated_data["plan_slug"])
        now = timezone.now()

        subscription = billing_services.current_subscription(organization=organization)
        if subscription is None:
            raise NoActiveSubscriptionError

        try:
            is_upgrade, charge = billing_services.plan_change_preview(
                subscription=subscription, new_plan=new_plan, now=now
            )
        except billing_errors.SamePlan as exc:
            raise SamePlanError from exc

        if is_upgrade and charge > 0:
            method = payments_services.default_payment_method(organization=organization)
            if method is None:
                raise NoPaymentMethodError

            gateway = get_payment_gateway()
            reference = f"chg_{subscription.pk}_{secrets.token_urlsafe(12)}"
            result = gateway.charge_authorization(
                amount=charge,
                currency=new_plan.currency,
                email=_caller(request).email,
                authorization_code=method.authorization_code,
                reference=reference,
            )
            if not result.success:
                payments_services.finalize_payment(
                    organization=organization,
                    subscription=subscription,
                    amount=charge,
                    currency=new_plan.currency,
                    purpose=Payment.Purpose.PLAN_CHANGE,
                    provider_reference=reference,
                    status=Payment.Status.FAILED,
                    failure_reason=result.failure_reason,
                    now=now,
                )
                raise ChargeFailedError

            subscription, _ = billing_services.change_plan(
                subscription=subscription, new_plan=new_plan, now=now
            )
            payments_services.finalize_payment(
                organization=organization,
                subscription=subscription,
                amount=charge,
                currency=new_plan.currency,
                purpose=Payment.Purpose.PLAN_CHANGE,
                provider_reference=reference,
                status=Payment.Status.SUCCESS,
                now=now,
            )
        else:
            subscription, _ = billing_services.change_plan(
                subscription=subscription, new_plan=new_plan, now=now
            )

        return Response(SubscriptionSerializer(_subscription_payload(subscription)).data)


class CancelView(CsrfProtectedAPIView):
    permission_classes = [HasOrgPermission(access_catalogue.BILLING_MANAGE)]

    @extend_schema(request=CancelSerializer, responses=SubscriptionSerializer)
    def post(self, request: Request, slug: str) -> Response:
        organization = get_organization(request)
        form = CancelSerializer(data=request.data)
        form.is_valid(raise_exception=True)
        now = timezone.now()

        subscription = billing_services.current_subscription(organization=organization)
        if subscription is None:
            raise NoActiveSubscriptionError

        subscription = billing_services.cancel(
            subscription=subscription,
            now=now,
            at_period_end=form.validated_data["at_period_end"],
        )

        recipient = org_owner_user(organization)
        if recipient is not None:
            dispatch_event(
                event_type=notification_catalogue.SUBSCRIPTION_CANCELED,
                recipients=[recipient],
                title="Subscription canceled",
                body=f"Your {subscription.plan.name} subscription has been canceled.",
                data={"plan": subscription.plan.slug, "subscription_id": subscription.pk},
                organization=organization,
                key=f"{subscription.pk}:canceled",
            )

        return Response(SubscriptionSerializer(_subscription_payload(subscription)).data)
