"""Flat billing routes: the public plan catalogue.

Org-scoped billing routes (subscription, payments, invoices) live in
org_urls.py, included from api/v1/orgs/urls.py under
`<slug:slug>/billing/` — see that module's docstring for why.
"""

from django.urls import path

from .views import PlanListView

app_name = "billing"

urlpatterns = [
    path("plans/", PlanListView.as_view(), name="plan-list"),
]
