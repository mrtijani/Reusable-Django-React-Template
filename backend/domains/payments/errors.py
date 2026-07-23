"""Payments domain exceptions.

Services raise these; the delivery layer translates them to HTTP responses. The
domain never raises an HTTP exception itself, which is what lets these same
rules hold when the caller is a management command or the Django admin.
"""


class PaymentsError(Exception):
    """Base class for every payments domain failure."""
