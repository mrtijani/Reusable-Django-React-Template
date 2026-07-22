"""One error shape for the whole API.

Clients parse errors. If Phase 2 returns {"detail": ...}, Phase 3 returns
{"errors": [...]}, and Phase 4 returns something else again, every generated
product writes three error handlers. This handler is what makes that a single
shape that later phases extend rather than replace.
"""

from __future__ import annotations

from typing import Any

from rest_framework import exceptions
from rest_framework.response import Response
from rest_framework.test import APIClient

from api.v1.errors import CodedAPIException, api_exception_handler

CONTEXT: dict[str, Any] = {}


def _envelope(exc: Exception) -> dict[str, Any]:
    response = api_exception_handler(exc, CONTEXT)
    assert isinstance(response, Response)
    data: dict[str, Any] = response.data
    return data


def test_a_validation_error_reports_the_offending_fields() -> None:
    exc = exceptions.ValidationError({"email": ["This field is required."]})

    body = _envelope(exc)

    assert body["error"]["code"] == "validation_error"
    assert body["error"]["details"] == {"email": ["This field is required."]}


def test_a_simple_error_carries_its_message_and_no_details() -> None:
    body = _envelope(exceptions.NotFound())

    assert body["error"]["code"] == "not_found"
    assert body["error"]["message"] == "Not found."
    assert body["error"]["details"] is None


def test_a_coded_exception_keeps_its_own_code() -> None:
    class Teapot(CodedAPIException):
        status_code = 418
        default_detail = "I am a teapot."
        default_code = "teapot"

    body = _envelope(Teapot())

    assert body["error"]["code"] == "teapot"
    assert body["error"]["message"] == "I am a teapot."


def test_an_unrecognised_exception_is_not_swallowed() -> None:
    """Anything DRF will not handle must keep bubbling up to become a 500.

    Wrapping a programming error in a tidy envelope hides it from error
    tracking, which is worse than a stack trace.
    """
    assert api_exception_handler(ZeroDivisionError("boom"), CONTEXT) is None


def test_the_envelope_is_applied_to_a_real_request() -> None:
    """The handler is only useful if it is actually wired into settings."""
    response = APIClient().post("/api/v1/health/", {})

    assert response.status_code == 405
    assert response.json() == {
        "error": {
            "code": "method_not_allowed",
            "message": 'Method "POST" not allowed.',
            "details": None,
        }
    }
