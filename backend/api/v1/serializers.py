"""Serialisation for the v1 API. Shapes domain objects into wire format; it
makes no decisions."""

from rest_framework import serializers


class HealthComponentsSerializer(serializers.Serializer):
    database = serializers.BooleanField()
    redis = serializers.BooleanField()
    celery = serializers.BooleanField()


class HealthReportSerializer(serializers.Serializer):
    healthy = serializers.BooleanField()
    components = HealthComponentsSerializer()
