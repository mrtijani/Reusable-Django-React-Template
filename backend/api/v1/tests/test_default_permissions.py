"""Default-deny: a view that forgets permission_classes must fail closed.

Every view in this codebase declares its own permission_classes, so nothing
today exercises DRF's default. This proves the default itself, independent of
any view choosing to override it, so a future view that omits the
declaration is rejected rather than left open by accident.
"""

from __future__ import annotations

from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView

from config.settings.base import REST_FRAMEWORK


class _NoPermissionsDeclaredView(APIView):
    """A view with no permission_classes of its own, used only to prove that
    DRF's project-wide default denies it. Never wired into urls.py — a route
    would defeat the point, which is testing the default in isolation."""

    def get(self, request: Request) -> Response:  # pragma: no cover - never reached
        return Response({"ok": True})


def test_the_configured_default_is_deny() -> None:
    assert REST_FRAMEWORK["DEFAULT_PERMISSION_CLASSES"] == [
        "rest_framework.permissions.IsAuthenticated"
    ]


def test_a_view_declaring_no_permission_classes_rejects_an_anonymous_request() -> None:
    request = APIRequestFactory().get("/")
    response = _NoPermissionsDeclaredView.as_view()(request)

    assert response.status_code == 401
