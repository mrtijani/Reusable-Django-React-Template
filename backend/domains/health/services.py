"""System health as a business concern.

This module imports nothing from api/, tasks/, integrations/, or Django. It
receives probes as arguments, which is what keeps it testable with fakes and
independent of how the infrastructure is actually reached. Concrete probes live
in integrations/probes.py and are wired together at the delivery layer.
"""

from __future__ import annotations

import dataclasses
from collections.abc import Callable

Probe = Callable[[], bool]


@dataclasses.dataclass(frozen=True)
class HealthReport:
    """The reachability of each infrastructure dependency."""

    database: bool
    redis: bool
    celery: bool

    @property
    def healthy(self) -> bool:
        return self.database and self.redis and self.celery


def _run(probe: Probe) -> bool:
    """Run a probe, treating any failure as unhealthy rather than an error.

    A health endpoint that raises when a dependency is down is useless — the
    caller needs the report, not the exception.
    """
    try:
        return bool(probe())
    except Exception:
        return False


def check_system_health(
    *,
    probe_database: Probe,
    probe_redis: Probe,
    probe_celery: Probe,
) -> HealthReport:
    """Report on each infrastructure dependency without raising."""
    return HealthReport(
        database=_run(probe_database),
        redis=_run(probe_redis),
        celery=_run(probe_celery),
    )
