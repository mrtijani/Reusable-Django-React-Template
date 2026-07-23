"""Wire shapes for the billing endpoints. They shape data; they decide nothing.

Plain Serializers rather than ModelSerializers, as in api/v1/orgs/serializers.py:
the subscription payload in particular is assembled from more than one model
(a subscription, its plan, and an entitlement snapshot resolved by the domain),
and a ModelSerializer would tempt the next person to widen the response by
adding a model field rather than by deciding what the API publishes.
"""

from __future__ import annotations

from rest_framework import serializers


class PlanEntitlementSerializer(serializers.Serializer):
    key = serializers.CharField()
    value = serializers.JSONField()


class PlanSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    group = serializers.CharField()
    slug = serializers.CharField()
    name = serializers.CharField()
    description = serializers.CharField()
    interval = serializers.CharField()
    amount = serializers.IntegerField()
    currency = serializers.CharField()
    trial_days = serializers.IntegerField()
    entitlements = PlanEntitlementSerializer(many=True)


class PlanSummarySerializer(serializers.Serializer):
    """The plan as it rides along inside a subscription payload — no entitlements
    nested here; the snapshot next to it already carries the resolved values."""

    id = serializers.IntegerField()
    slug = serializers.CharField()
    name = serializers.CharField()
    interval = serializers.CharField()
    amount = serializers.IntegerField()
    currency = serializers.CharField()


class SubscriptionSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    status = serializers.CharField()
    plan = PlanSummarySerializer()
    current_period_start = serializers.DateTimeField(allow_null=True)
    current_period_end = serializers.DateTimeField(allow_null=True)
    trial_end = serializers.DateTimeField(allow_null=True)
    cancel_at_period_end = serializers.BooleanField()
    canceled_at = serializers.DateTimeField(allow_null=True)
    grace_until = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()
    updated_at = serializers.DateTimeField()


class SubscriptionSnapshotSerializer(serializers.Serializer):
    """The response of the subscription view: the subscription (or None) plus
    the org's resolved entitlement snapshot, so a client never has to compute
    the free-tier fallback itself."""

    subscription = SubscriptionSerializer(allow_null=True)
    entitlements = serializers.DictField()


class PaymentSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    amount = serializers.IntegerField()
    currency = serializers.CharField()
    status = serializers.CharField()
    purpose = serializers.CharField()
    provider = serializers.CharField()
    provider_reference = serializers.CharField()
    failure_reason = serializers.CharField()
    created_at = serializers.DateTimeField()
    paid_at = serializers.DateTimeField(allow_null=True)


class InvoiceSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    number = serializers.CharField()
    amount = serializers.IntegerField()
    currency = serializers.CharField()
    period_start = serializers.DateTimeField(allow_null=True)
    period_end = serializers.DateTimeField(allow_null=True)
    line_items = serializers.ListField()
    issued_at = serializers.DateTimeField()


class CheckoutSerializer(serializers.Serializer):
    """POST checkout/ — the client names a plan; it never names an amount."""

    plan_slug = serializers.SlugField()


class CheckoutResponseSerializer(serializers.Serializer):
    authorization_url = serializers.CharField()
    reference = serializers.CharField()


class ChangePlanSerializer(serializers.Serializer):
    plan_slug = serializers.SlugField()


class CancelSerializer(serializers.Serializer):
    at_period_end = serializers.BooleanField(required=False, default=False)


class VerifyResultSerializer(serializers.Serializer):
    status = serializers.CharField()
