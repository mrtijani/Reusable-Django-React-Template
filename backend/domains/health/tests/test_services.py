"""The health domain is pure: it receives probes and reports on them.

These tests use fakes and touch no infrastructure, which is the point of the
dependency-injection design.
"""

from collections.abc import Callable

from domains.health.services import HealthReport, check_system_health


def _always(value: bool) -> Callable[[], bool]:
    return lambda: value


def _raises() -> Callable[[], bool]:
    def probe() -> bool:
        raise ConnectionError("unreachable")

    return probe


def test_reports_all_healthy_when_every_probe_succeeds() -> None:
    report = check_system_health(
        probe_database=_always(True),
        probe_redis=_always(True),
        probe_celery=_always(True),
    )
    assert report == HealthReport(database=True, redis=True, celery=True)
    assert report.healthy is True


def test_reports_unhealthy_component_when_a_probe_returns_false() -> None:
    report = check_system_health(
        probe_database=_always(True),
        probe_redis=_always(False),
        probe_celery=_always(True),
    )
    assert report.redis is False
    assert report.healthy is False


def test_a_raising_probe_is_reported_as_unhealthy_not_propagated() -> None:
    report = check_system_health(
        probe_database=_raises(),
        probe_redis=_always(True),
        probe_celery=_always(True),
    )
    assert report.database is False
    assert report.healthy is False


def test_report_is_immutable() -> None:
    import dataclasses

    import pytest

    report = check_system_health(
        probe_database=_always(True),
        probe_redis=_always(True),
        probe_celery=_always(True),
    )
    with pytest.raises(dataclasses.FrozenInstanceError):
        report.database = False  # type: ignore[misc]
