"""Phase 3 left reconcile silently un-notifying: it activated a subscription and
created the invoice for a recovered charge, but sent nothing. Closing that gap."""

from __future__ import annotations

import datetime as dt
from unittest import mock

import pytest
from django.utils import timezone
from pytest_django.fixtures import DjangoCaptureOnCommitCallbacks

from domains.accounts.models import User
from domains.billing.models import Plan, Subscription
from domains.notifications import catalogue
from domains.notifications.models import Notification
from domains.organizations.models import Organization
from domains.payments.models import Payment
from domains.payments.ports import ChargeResult
from tasks import billing as billing_tasks

pytestmark = pytest.mark.django_db


@pytest.fixture
def plan() -> Plan:
    return Plan.objects.create(
        group="pro",
        slug="pro-monthly",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
    )


def test_reconcile_notifies_when_it_recovers_a_paid_charge(
    django_capture_on_commit_callbacks: DjangoCaptureOnCommitCallbacks,
    org: Organization,
    owner: User,
    plan: Plan,
) -> None:
    subscription = Subscription.objects.create(
        organization=org, plan=plan, status=Subscription.Status.INCOMPLETE
    )
    stale = timezone.now() - dt.timedelta(hours=2)
    payment = Payment.objects.create(
        organization=org,
        subscription=subscription,
        amount=plan.amount,
        currency=plan.currency,
        purpose=Payment.Purpose.INITIAL,
        provider_reference="recovered-ref",
        status=Payment.Status.PENDING,
    )
    Payment.objects.filter(pk=payment.pk).update(created_at=stale)

    gateway = mock.MagicMock()
    gateway.verify_transaction.return_value = ChargeResult(
        success=True,
        reference="recovered-ref",
        amount=plan.amount,
        authorization_code="AUTH_recovered",
        customer_code="CUS_recovered",
        last4="4242",
        card_type="visa",
        exp_month="12",
        exp_year="2030",
        failure_reason="",
    )

    with django_capture_on_commit_callbacks(execute=True):
        with mock.patch("tasks.billing.get_payment_gateway", return_value=gateway):
            billing_tasks.reconcile_pending_payments()

    subscription.refresh_from_db()
    assert subscription.status == Subscription.Status.ACTIVE, "the end state, not just no crash"
    assert Notification.objects.filter(
        recipient=owner, event_type=catalogue.PAYMENT_RECEIVED
    ).exists(), "a recovered charge must notify, like verify and the webhook do"
