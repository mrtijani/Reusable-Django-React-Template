"""Wire shapes for the notification endpoints. They shape data; they decide nothing.

Plain Serializers rather than ModelSerializers, as in api/v1/billing/serializers.py:
the preference payload is assembled by a domain service (defaults merged with
overrides) and has no single model behind it at all.
"""

from __future__ import annotations

from rest_framework import serializers

from domains.notifications import catalogue


class NotificationSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    category = serializers.CharField()
    event_type = serializers.CharField()
    title = serializers.CharField()
    body = serializers.CharField()
    data = serializers.JSONField()  # type: ignore[assignment]
    organization = serializers.SlugField(source="organization.slug", allow_null=True)
    read_at = serializers.DateTimeField(allow_null=True)
    created_at = serializers.DateTimeField()


class UnreadCountSerializer(serializers.Serializer):
    unread = serializers.IntegerField()


class ReadAllResultSerializer(serializers.Serializer):
    updated = serializers.IntegerField()


class PreferenceRowSerializer(serializers.Serializer):
    """One category's row of the matrix: every channel, always fully populated."""

    category = serializers.CharField()
    label = serializers.CharField()  # type: ignore[assignment]
    channels = serializers.DictField(child=serializers.BooleanField())


class PreferenceUpdateSerializer(serializers.Serializer):
    """One cell of the matrix. Validated against the catalogue here so an
    unknown category is a 400 rather than a 500 from deep in a domain service."""

    category = serializers.CharField()
    channel = serializers.CharField()
    enabled = serializers.BooleanField()

    def validate_category(self, value: str) -> str:
        if value not in catalogue.CATEGORIES:
            raise serializers.ValidationError(f"Unknown category: {value}")
        return value

    def validate_channel(self, value: str) -> str:
        if value not in catalogue.CHANNELS:
            raise serializers.ValidationError(f"Unknown channel: {value}")
        return value


class PreferenceUpdateRequestSerializer(serializers.Serializer):
    preferences = PreferenceUpdateSerializer(many=True)
