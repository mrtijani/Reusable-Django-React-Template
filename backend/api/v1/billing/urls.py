"""Flat billing routes: the public plan catalogue and the Paystack webhook.

Org-scoped billing routes (subscription, payments, invoices) live in
org_urls.py, included from api/v1/orgs/urls.py under
`<slug:slug>/billing/` — see that module's docstring for why.

The webhook route is flat for the same reason PlanListView is: Paystack
calls it with no organization context whatsoever (no slug in the URL, no
session, no org-scoped auth) — the org is recovered from the payload's
metadata inside the view itself, not from the URL.
"""

from django.urls import path

from .views import PlanListView
from .webhook import PaystackWebhookView

app_name = "billing"

urlpatterns = [
    path("plans/", PlanListView.as_view(), name="plan-list"),
    path("webhook/paystack/", PaystackWebhookView.as_view(), name="webhook-paystack"),
]
