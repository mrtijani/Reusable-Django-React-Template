"""The API's single error shape.

DRF's default handler returns whatever shape each exception happens to carry —
a string for NotFound, a dict for ValidationError, a list for some others. This
normalises all of them to one envelope so a client writes one parser:

    {"error": {"code": "...", "message": "...", "details": ... | null}}

`code` is the contract. It is machine-readable and stable; `message` is for
humans and may be reworded freely.
"""

from __future__ import annotations

from typing import Any

from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler


class CodedAPIException(exceptions.APIException):
    """An APIException whose `default_code` is part of the API contract.

    Delivery-layer translations of domain errors subclass this, so the mapping
    from a domain failure to a client-visible code lives in one place per
    failure rather than being spelled out at each raise site.
    """

    status_code = 400
    default_detail = "The request could not be processed."
    default_code = "error"


def _code_of(exc: Exception) -> str:
    detail = getattr(exc, "detail", None)
    # DRF's ErrorDetail is a str subclass carrying `.code`; prefer it, because
    # raise-site codes are more specific than the class default.
    code = getattr(detail, "code", None) or getattr(exc, "default_code", None)
    return str(code) if code else "error"


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response | None:
    """Rewrite every DRF-handled failure into the shared envelope.

    Returning None for anything DRF does not recognise is deliberate: an
    unhandled exception must stay unhandled so it surfaces as a 500 and reaches
    error tracking, instead of being disguised as a tidy 400.
    """
    response = drf_exception_handler(exc, context)
    if response is None:
        return None

    details: Any = None
    if isinstance(exc, exceptions.ValidationError):
        code = "validation_error"
        message = "The request payload is invalid."
        details = response.data
    elif isinstance(response.data, dict | list):
        code = _code_of(exc)
        detail = getattr(exc, "detail", None)
        message = str(detail) if isinstance(detail, str) else "The request could not be processed."
        details = response.data if isinstance(response.data, list) else None
    else:
        code = _code_of(exc)
        message = str(response.data)

    response.data = {"error": {"code": code, "message": message, "details": details}}
    return response
