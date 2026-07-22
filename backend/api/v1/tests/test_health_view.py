"""The view orchestrates: it wires probes to the domain and serialises the result.
It must contain no health logic of its own."""

from unittest import mock

import pytest
from rest_framework.test import APIClient

from domains.health.services import HealthReport


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def test_returns_200_and_full_report_when_everything_is_healthy(client: APIClient) -> None:
    healthy = HealthReport(database=True, redis=True, celery=True)
    with mock.patch("api.v1.views.check_system_health", return_value=healthy):
        response = client.get("/api/v1/health/")

    assert response.status_code == 200
    assert response.json() == {
        "healthy": True,
        "components": {"database": True, "redis": True, "celery": True},
    }


def test_returns_503_when_any_component_is_unhealthy(client: APIClient) -> None:
    degraded = HealthReport(database=True, redis=False, celery=True)
    with mock.patch("api.v1.views.check_system_health", return_value=degraded):
        response = client.get("/api/v1/health/")

    assert response.status_code == 503
    assert response.json()["healthy"] is False
    assert response.json()["components"]["redis"] is False


def test_view_passes_the_concrete_probes_to_the_domain(client: APIClient) -> None:
    """Guards the wiring: the view must inject integrations' probes, not its own."""
    from integrations import probes

    healthy = HealthReport(database=True, redis=True, celery=True)
    with mock.patch("api.v1.views.check_system_health", return_value=healthy) as spy:
        client.get("/api/v1/health/")

    spy.assert_called_once_with(
        probe_database=probes.probe_database,
        probe_redis=probes.probe_redis,
        probe_celery=probes.probe_celery,
    )
