"""Billing read delivery.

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
"""

from __future__ import annotations

from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response

from api.v1.csrf import CsrfProtectedAPIView, CsrfProtectedGenericAPIView
from api.v1.permissions import HasOrgPermission, get_organization
from domains.access import catalogue as access_catalogue
from domains.billing import catalogue as billing_catalogue
from domains.billing import services as billing_services
from domains.billing.models import Plan, Subscription
from domains.organizations.models import Organization
from domains.payments.models import Invoice, Payment

from .serializers import (
    InvoiceSerializer,
    PaymentSerializer,
    PlanSerializer,
    SubscriptionSnapshotSerializer,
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

    def get(self, request: Request, slug: str, invoice_id: int) -> Response:
        organization = get_organization(request)
        invoice = _own_invoice(organization, invoice_id)
        return Response(InvoiceSerializer(_invoice_payload(invoice)).data)
