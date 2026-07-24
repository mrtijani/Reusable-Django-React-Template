"""Infrastructure adapters for the notifications domain."""

from .queue import CeleryDeliveryQueue

__all__ = ["CeleryDeliveryQueue"]
