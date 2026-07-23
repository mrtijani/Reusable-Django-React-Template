"""Billing failures, expressed as HTTP.

The same arrangement as api/v1/orgs/exceptions.py: the domain raises its own
errors and knows nothing about status codes, and this module is the entire
mapping, in one place, so every choice is reviewable side by side.

409, not 400, for the state conflicts below. The request is well-formed and
the caller is authorized; the refusal is about the state of the subscription.

These four are defined now, ahead of the write endpoints (Task 14) that raise
them, so the mapping from domains.billing.errors / domains.payments.errors to
a client-visible code lives in one reviewable place from the start.
"""

from __future__ import annotations

from rest_framework import status

from api.v1.errors import CodedAPIException


class AlreadySubscribedError(CodedAPIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "This organization already has an active or pending subscription."
    default_code = "already_subscribed"


class NoActiveSubscriptionError(CodedAPIException):
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "This organization has no active subscription."
    default_code = "no_active_subscription"


class SamePlanError(CodedAPIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "The organization is already subscribed to that plan."
    default_code = "same_plan"


class NoPaymentMethodError(CodedAPIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "No saved payment method is available to charge."
    default_code = "no_payment_method"


class ChargeFailedError(CodedAPIException):
    status_code = status.HTTP_402_PAYMENT_REQUIRED
    default_detail = "The charge for this plan change was declined."
    default_code = "charge_failed"
