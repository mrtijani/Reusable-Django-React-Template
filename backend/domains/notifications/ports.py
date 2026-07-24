"""Interfaces the notifications domain requires of the outside world.

The domain declares these; integrations/ implements them. That direction is what
lets emit() schedule background delivery without importing celery — which the
layering contract forbids and backend/tests/test_architecture.py enforces.
"""

from __future__ import annotations

from typing import Protocol


class DeliveryQueue(Protocol):
    """Schedules one outbound delivery for background processing.

    Implementations live in integrations/notifications/.
    """

    def enqueue(self, *, delivery_id: int) -> None: ...
