"""Org-scoped billing routes, included from api/v1/orgs/urls.py under
`<slug:slug>/billing/`.

Routed under orgs/ rather than a flat `/api/v1/billing/<slug>/...` so these
reuse HasOrgPermission + get_organization unchanged and inherit the
404-not-403 no-enumeration behaviour for free — see api/v1/permissions.py and
api/v1/billing/views.py's module docstring. This supersedes the spec's flat
`/billing/subscription/` sketch; the public plan catalogue and the (future)
webhook stay flat, in urls.py.
"""

from django.urls import path

from .views import InvoiceDetailView, InvoiceListView, PaymentListView, SubscriptionView

app_name = "billing_org"

urlpatterns = [
    path("subscription/", SubscriptionView.as_view(), name="subscription"),
    path("payments/", PaymentListView.as_view(), name="payment-list"),
    path("invoices/", InvoiceListView.as_view(), name="invoice-list"),
    path("invoices/<int:invoice_id>/", InvoiceDetailView.as_view(), name="invoice-detail"),
]
