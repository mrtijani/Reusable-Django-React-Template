"""Billing Celery tasks, run eagerly against a FakePaymentGateway.

CELERY_TASK_ALWAYS_EAGER is set in config.settings.test, so calling a task's
undecorated Python function (or task()) runs it inline, synchronously, in the
current test transaction — no worker needed.
"""

from __future__ import annotations

import datetime as dt
from typing import Any
from unittest import mock

import pytest
from pytest_django.fixtures import SettingsWrapper

from domains.accounts.models import User
from domains.billing.models import Plan, Subscription
from domains.organizations import services as org_services
from domains.organizations.models import Organization
from domains.organizations.services import OWNER
from domains.payments.models import Invoice, Payment, PaymentMethod
from domains.payments.tests.conftest import FakePaymentGateway

pytestmark = pytest.mark.django_db

PAST = dt.datetime(2020, 1, 1, tzinfo=dt.UTC)


def _plan(**overrides: Any) -> Plan:
    defaults: dict[str, Any] = dict(
        group="pro",
        slug="pro-m",
        name="Pro",
        interval=Plan.Interval.MONTHLY,
        amount=500000,
        currency="NGN",
    )
    defaults.update(overrides)
    return Plan.objects.create(**defaults)


def _ensure_owner_membership(org: Organization, owner: User) -> None:
    """The org fixture already makes `owner` the Owner; membership.role.name == OWNER
    is asserted transitively by _org_owner_email finding an address at all."""
    assert org.memberships.filter(user=owner, role__name=OWNER).exists()


# ---- renew_due_subscriptions -------------------------------------------------


def test_renew_charges_and_extends_on_success(
    org: Organization, owner: User, settings: SettingsWrapper
) -> None:
    settings.BILLING_GRACE_DAYS = 3
    _ensure_owner_membership(org, owner)
    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_start=PAST,
        current_period_end=PAST,
    )
    PaymentMethod.objects.create(
        organization=org, authorization_code="AUTH", last4="4242", is_default=True
    )

    with mock.patch(
        "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=True)
    ):
        from tasks.billing import renew_due_subscriptions

        renew_due_subscriptions()

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.ACTIVE
    assert sub.current_period_end is not None
    assert sub.current_period_end > PAST
    payment = Payment.objects.get(subscription=sub)
    assert payment.status == Payment.Status.SUCCESS
    assert payment.purpose == Payment.Purpose.RENEWAL


def test_renew_is_idempotent_for_the_same_due_period(
    org: Organization, owner: User, settings: SettingsWrapper
) -> None:
    """Actually re-running renew_due_subscriptions() twice for a subscription that
    stays selectable as due across both runs (renew_success is stubbed to a
    no-op so current_period_end never advances) must not double-charge: one
    Payment row for the deterministic reference, and the gateway records only
    one charge attempt for it."""
    settings.BILLING_GRACE_DAYS = 3
    _ensure_owner_membership(org, owner)
    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_start=PAST,
        current_period_end=PAST,
    )
    PaymentMethod.objects.create(
        organization=org, authorization_code="AUTH", last4="4242", is_default=True
    )

    gateway = FakePaymentGateway(succeed=True)
    from tasks.billing import _renewal_reference, renew_due_subscriptions

    reference = _renewal_reference(subscription=sub, period_end=PAST)

    with (
        mock.patch("tasks.billing.get_payment_gateway", return_value=gateway),
        mock.patch("tasks.billing.billing_services.renew_success"),
    ):
        renew_due_subscriptions()
        # Same due period is still selectable (renew_success is a no-op, so
        # current_period_end never advanced past `now`) - a genuine second
        # run, not a comparison of a pure function to itself.
        renew_due_subscriptions()

    assert Payment.objects.filter(provider_reference=reference).count() == 1
    charge_calls_for_reference = [
        call
        for call in gateway.calls
        if call.name == "charge" and call.kwargs["reference"] == reference
    ]
    assert len(charge_calls_for_reference) == 1


def test_renew_does_not_charge_a_subscription_scheduled_to_cancel(
    org: Organization, owner: User, settings: SettingsWrapper
) -> None:
    settings.BILLING_GRACE_DAYS = 3
    _ensure_owner_membership(org, owner)
    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_start=PAST,
        current_period_end=PAST,
        cancel_at_period_end=True,
    )
    PaymentMethod.objects.create(
        organization=org, authorization_code="AUTH", last4="4242", is_default=True
    )

    gateway = FakePaymentGateway(succeed=True)
    with mock.patch("tasks.billing.get_payment_gateway", return_value=gateway):
        from tasks.billing import renew_due_subscriptions

        renew_due_subscriptions()

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.EXPIRED
    assert sub.canceled_at is not None
    assert not any(call.name == "charge" for call in gateway.calls)
    assert not Payment.objects.filter(subscription=sub).exists()


def test_renew_failed_charge_moves_to_past_due_with_grace(
    org: Organization, owner: User, settings: SettingsWrapper
) -> None:
    settings.BILLING_GRACE_DAYS = 3
    _ensure_owner_membership(org, owner)
    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_start=PAST,
        current_period_end=PAST,
    )
    PaymentMethod.objects.create(
        organization=org, authorization_code="AUTH", last4="4242", is_default=True
    )

    with mock.patch(
        "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=False)
    ):
        from tasks.billing import renew_due_subscriptions

        renew_due_subscriptions()

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.PAST_DUE
    assert sub.grace_until is not None
    payment = Payment.objects.get(subscription=sub)
    assert payment.status == Payment.Status.FAILED


def test_renew_with_no_default_payment_method_is_treated_as_a_failed_charge(
    org: Organization, owner: User, settings: SettingsWrapper
) -> None:
    settings.BILLING_GRACE_DAYS = 3
    _ensure_owner_membership(org, owner)
    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_start=PAST,
        current_period_end=PAST,
    )

    with mock.patch(
        "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=True)
    ):
        from tasks.billing import renew_due_subscriptions

        renew_due_subscriptions()

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.PAST_DUE
    payment = Payment.objects.get(subscription=sub)
    assert payment.status == Payment.Status.FAILED


def test_renew_batch_continues_past_one_bad_subscription(
    org: Organization, owner: User, settings: SettingsWrapper
) -> None:
    """A raise from processing one subscription must not stop the others.

    Two due subscriptions exist; _renew_one is forced to raise for the first
    one the (newest-first) queryset yields and to succeed for the second.
    The task must not propagate the exception, and must still have attempted
    both rows.
    """
    settings.BILLING_GRACE_DAYS = 3
    _ensure_owner_membership(org, owner)
    plan = _plan()
    other_owner = User.objects.create_user(email="owner2@example.com", password="pw-12345")
    other_org = org_services.create_organization(name="Beta", owner=other_owner, now=PAST)

    Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_start=PAST,
        current_period_end=PAST,
    )
    Subscription.objects.create(
        organization=other_org,
        plan=plan,
        status=Subscription.Status.ACTIVE,
        current_period_start=PAST,
        current_period_end=PAST,
    )

    with (
        mock.patch(
            "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=True)
        ),
        mock.patch(
            "tasks.billing._renew_one", side_effect=[RuntimeError("boom"), None]
        ) as renew_one,
    ):
        from tasks.billing import renew_due_subscriptions

        renew_due_subscriptions()  # must not raise

    assert renew_one.call_count == 2


# ---- end_trials ---------------------------------------------------------------


def test_end_trials_activates_on_successful_charge(
    org: Organization, owner: User, settings: SettingsWrapper
) -> None:
    settings.BILLING_GRACE_DAYS = 3
    _ensure_owner_membership(org, owner)
    plan = _plan(trial_days=14)
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.TRIALING,
        trial_end=PAST,
    )
    PaymentMethod.objects.create(
        organization=org, authorization_code="AUTH", last4="4242", is_default=True
    )

    with mock.patch(
        "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=True)
    ):
        from tasks.billing import end_trials

        end_trials()

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.ACTIVE
    payment = Payment.objects.get(subscription=sub)
    assert payment.status == Payment.Status.SUCCESS


def test_end_trials_failed_charge_moves_to_past_due(
    org: Organization, owner: User, settings: SettingsWrapper
) -> None:
    settings.BILLING_GRACE_DAYS = 3
    _ensure_owner_membership(org, owner)
    plan = _plan(trial_days=14)
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.TRIALING,
        trial_end=PAST,
    )
    PaymentMethod.objects.create(
        organization=org, authorization_code="AUTH", last4="4242", is_default=True
    )

    with mock.patch(
        "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=False)
    ):
        from tasks.billing import end_trials

        end_trials()

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.PAST_DUE
    assert sub.grace_until is not None


# ---- expire_past_due_subscriptions --------------------------------------------


def test_expire_moves_grace_elapsed_subscription_to_expired(org: Organization, owner: User) -> None:
    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.PAST_DUE,
        current_period_start=PAST,
        current_period_end=PAST,
        grace_until=PAST,
    )

    from tasks.billing import expire_past_due_subscriptions

    expire_past_due_subscriptions()

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.EXPIRED


def test_expire_leaves_subscriptions_still_in_grace_alone(org: Organization, owner: User) -> None:
    plan = _plan()
    future = _now_plus_days(30)
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.PAST_DUE,
        current_period_start=PAST,
        current_period_end=PAST,
        grace_until=future,
    )

    from tasks.billing import expire_past_due_subscriptions

    expire_past_due_subscriptions()

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.PAST_DUE


def _now_plus_days(days: int) -> dt.datetime:
    from django.utils import timezone

    return timezone.now() + dt.timedelta(days=days)


# ---- reconcile_pending_payments ------------------------------------------------


def test_reconcile_flips_a_stale_pending_payment_to_success(org: Organization, owner: User) -> None:
    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.INCOMPLETE,
    )
    payment = Payment.objects.create(
        organization=org,
        subscription=sub,
        amount=500000,
        currency="NGN",
        purpose=Payment.Purpose.INITIAL,
        provider_reference="chk_stale_ref",
        status=Payment.Status.PENDING,
        created_at=PAST,
    )

    with mock.patch(
        "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=True)
    ):
        from tasks.billing import reconcile_pending_payments

        reconcile_pending_payments()

    payment.refresh_from_db()
    assert payment.status == Payment.Status.SUCCESS
    assert payment.paid_at is not None


def test_reconcile_flips_a_stale_pending_payment_to_failed(org: Organization, owner: User) -> None:
    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.INCOMPLETE,
    )
    payment = Payment.objects.create(
        organization=org,
        subscription=sub,
        amount=500000,
        currency="NGN",
        purpose=Payment.Purpose.INITIAL,
        provider_reference="chk_stale_ref_2",
        status=Payment.Status.PENDING,
        created_at=PAST,
    )

    with mock.patch(
        "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=False)
    ):
        from tasks.billing import reconcile_pending_payments

        reconcile_pending_payments()

    payment.refresh_from_db()
    assert payment.status == Payment.Status.FAILED


def test_reconcile_ignores_recently_created_pending_payments(
    org: Organization, owner: User
) -> None:
    from django.utils import timezone

    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.INCOMPLETE,
    )
    payment = Payment.objects.create(
        organization=org,
        subscription=sub,
        amount=500000,
        currency="NGN",
        purpose=Payment.Purpose.INITIAL,
        provider_reference="chk_fresh_ref",
        status=Payment.Status.PENDING,
        created_at=timezone.now(),
    )

    with mock.patch(
        "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=True)
    ):
        from tasks.billing import reconcile_pending_payments

        reconcile_pending_payments()

    payment.refresh_from_db()
    assert payment.status == Payment.Status.PENDING


def test_reconcile_activates_an_incomplete_subscription_from_a_verified_initial_payment(
    org: Organization, owner: User
) -> None:
    """Reconcile exists for the case where BOTH the webhook and the verify
    redirect were missed - so a stale PENDING INITIAL payment that the
    gateway now verifies as SUCCESS must run the same activation flow the
    webhook's charge.success handler does, not just flip the payment."""
    _ensure_owner_membership(org, owner)
    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.INCOMPLETE,
    )
    payment = Payment.objects.create(
        organization=org,
        subscription=sub,
        amount=500000,
        currency="NGN",
        purpose=Payment.Purpose.INITIAL,
        provider_reference="chk_missed_both",
        status=Payment.Status.PENDING,
        created_at=PAST,
    )

    with mock.patch(
        "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=True)
    ):
        from tasks.billing import reconcile_pending_payments

        reconcile_pending_payments()

    sub.refresh_from_db()
    payment.refresh_from_db()
    assert sub.status == Subscription.Status.ACTIVE
    assert payment.status == Payment.Status.SUCCESS
    assert PaymentMethod.objects.filter(organization=org, is_default=True).exists()
    assert Invoice.objects.filter(subscription=sub, payment=payment).count() == 1


def test_reconcile_activation_is_idempotent_on_a_second_run(org: Organization, owner: User) -> None:
    """A second reconcile pass over the same (now-terminal) payment must not
    re-activate the subscription or duplicate the invoice/PaymentMethod."""
    _ensure_owner_membership(org, owner)
    plan = _plan()
    sub = Subscription.objects.create(
        organization=org,
        plan=plan,
        status=Subscription.Status.INCOMPLETE,
    )
    Payment.objects.create(
        organization=org,
        subscription=sub,
        amount=500000,
        currency="NGN",
        purpose=Payment.Purpose.INITIAL,
        provider_reference="chk_missed_both_2",
        status=Payment.Status.PENDING,
        created_at=PAST,
    )

    with mock.patch(
        "tasks.billing.get_payment_gateway", return_value=FakePaymentGateway(succeed=True)
    ):
        from tasks.billing import reconcile_pending_payments

        reconcile_pending_payments()
        # Second pass: the payment is no longer PENDING, so it is no longer
        # selected by the stale-PENDING queryset at all - re-running the task
        # must be a pure no-op for it.
        reconcile_pending_payments()

    sub.refresh_from_db()
    assert sub.status == Subscription.Status.ACTIVE
    assert Payment.objects.filter(subscription=sub).count() == 1
    assert Invoice.objects.filter(subscription=sub).count() == 1
