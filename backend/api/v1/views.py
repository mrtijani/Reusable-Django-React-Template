"""Delivery layer for v1.

Views orchestrate: they gather dependencies, call into domains/, and serialise
the result. Any `if` statement expressing a business rule belongs in domains/,
not here.
"""

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from domains.health.services import check_system_health
from integrations import probes

from .serializers import HealthReportSerializer


class HealthView(APIView):
    """Report reachability of the system's infrastructure dependencies."""

    permission_classes = [AllowAny]

    def get(self, request: Request) -> Response:
        report = check_system_health(
            probe_database=probes.probe_database,
            probe_redis=probes.probe_redis,
            probe_celery=probes.probe_celery,
        )
        payload = HealthReportSerializer(
            {
                "healthy": report.healthy,
                "components": {
                    "database": report.database,
                    "redis": report.redis,
                    "celery": report.celery,
                },
            }
        ).data
        http_status = (
            status.HTTP_200_OK if report.healthy else status.HTTP_503_SERVICE_UNAVAILABLE
        )
        return Response(payload, status=http_status)
