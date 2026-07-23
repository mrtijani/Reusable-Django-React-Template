"""The token lives in an httpOnly cookie, so this class is what makes DRF find it.

Because JavaScript cannot read an httpOnly cookie, it also cannot set an
Authorization header — which is exactly why this class exists and why CSRF
protection (Task 8) becomes mandatory alongside it.
"""

from __future__ import annotations

import sys
import types

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import path
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.test import APIClient, APIRequestFactory
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken

from api.v1.authentication import CookieJWTAuthentication

pytestmark = pytest.mark.django_db

User = get_user_model()


class _ProtectedPingView(APIView):
    """Throwaway view, local to this test module, used only to prove the
    authentication class is actually wired into a live DRF request/response
    cycle. It must never be routed from the application's real urlconf —
    Task 8 owns real protected endpoints."""

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        return Response({"ok": True})


# A dedicated, in-memory urlconf so this test does not touch api/v1/urls.py.
# Registered in sys.modules because Django's ROOT_URLCONF override resolves a
# dotted module path, not an object.
_pipeline_urlconf = types.ModuleType("api.v1.tests._pipeline_urlconf")
_pipeline_urlconf.urlpatterns = [path("protected/", _ProtectedPingView.as_view())]  # type: ignore[attr-defined]
sys.modules[_pipeline_urlconf.__name__] = _pipeline_urlconf


@pytest.fixture
def user():  # type: ignore[no-untyped-def]
    person = User.objects.create_user(email="a@example.com", password="pw-12345")
    person.is_active = True
    person.save(update_fields=["is_active"])
    return person


def _request_with_cookies(**cookies: str):  # type: ignore[no-untyped-def]
    request = APIRequestFactory().get("/api/v1/health/")
    request.COOKIES.update(cookies)
    return request


def test_a_valid_access_cookie_authenticates(user) -> None:  # type: ignore[no-untyped-def]
    access = str(RefreshToken.for_user(user).access_token)

    result = CookieJWTAuthentication().authenticate(_request_with_cookies(access=access))

    assert result is not None
    assert result[0] == user


def test_no_cookie_means_no_authentication_attempt() -> None:
    """Returning None, not raising, lets AllowAny endpoints stay anonymous."""
    assert CookieJWTAuthentication().authenticate(_request_with_cookies()) is None


def test_a_garbage_cookie_is_rejected() -> None:
    with pytest.raises(AuthenticationFailed):
        CookieJWTAuthentication().authenticate(_request_with_cookies(access="not-a-jwt"))


def test_an_authorization_header_is_ignored(user) -> None:  # type: ignore[no-untyped-def]
    """Accepting the header too would reopen the XSS exfiltration path the
    httpOnly cookie was chosen to close."""
    access = str(RefreshToken.for_user(user).access_token)
    request = APIRequestFactory().get("/api/v1/health/", HTTP_AUTHORIZATION=f"Bearer {access}")

    assert CookieJWTAuthentication().authenticate(request) is None


def test_token_lifetimes_and_rotation_are_configured() -> None:
    import datetime as dt

    assert settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"] == dt.timedelta(minutes=15)
    assert settings.SIMPLE_JWT["REFRESH_TOKEN_LIFETIME"] == dt.timedelta(days=14)
    assert settings.SIMPLE_JWT["ROTATE_REFRESH_TOKENS"] is True
    assert settings.SIMPLE_JWT["BLACKLIST_AFTER_ROTATION"] is True


def test_a_tampered_signature_is_rejected(user) -> None:  # type: ignore[no-untyped-def]
    """`test_a_garbage_cookie_is_rejected` only proves a string that never
    looked like a JWT is refused. It says nothing about the security-relevant
    case: a token whose header and payload are perfectly well-formed but whose
    signature has been forged or corrupted. That is the path an attacker who
    can see (but not sign) a token would actually take."""
    access = str(RefreshToken.for_user(user).access_token)
    header, payload, signature = access.split(".")
    # Flip one base64url character so the token still has three segments and
    # still decodes structurally, but no longer verifies.
    flipped = "A" if signature[0] != "A" else "B"
    tampered = f"{header}.{payload}.{flipped}{signature[1:]}"

    with pytest.raises(AuthenticationFailed):
        CookieJWTAuthentication().authenticate(_request_with_cookies(access=tampered))


def test_an_expired_access_token_is_rejected(user) -> None:  # type: ignore[no-untyped-def]
    """`test_token_lifetimes_and_rotation_are_configured` only checks that
    ACCESS_TOKEN_LIFETIME is set to the intended value; it never proves expiry
    is enforced at authentication time. `AccessToken.lifetime` is bound once at
    import time from that setting, so `override_settings` cannot retroactively
    shorten it — instead the token's own `exp` claim is backdated directly and
    re-signed with the real key via `set_exp`, which is simplejwt's supported
    way to build a token that is already expired without sleeping in the test
    suite."""
    import datetime as dt

    access_token = RefreshToken.for_user(user).access_token
    access_token.set_exp(from_time=access_token.current_time - dt.timedelta(hours=1))
    access = str(access_token)

    with pytest.raises(AuthenticationFailed):
        CookieJWTAuthentication().authenticate(_request_with_cookies(access=access))


@override_settings(ROOT_URLCONF=_pipeline_urlconf.__name__)
def test_the_cookie_authenticates_through_a_real_drf_request(user) -> None:  # type: ignore[no-untyped-def]
    """Every other test in this file calls `.authenticate()` directly, which
    proves the class's internal logic but not that it is actually consulted
    by DRF: a typo or removal in DEFAULT_AUTHENTICATION_CLASSES would leave
    every one of those tests green while breaking every real request. Routing
    through APIClient and a live IsAuthenticated view closes that gap."""
    access = str(RefreshToken.for_user(user).access_token)
    client = APIClient()

    client.cookies[settings.AUTH_COOKIE_ACCESS_NAME] = access
    authenticated = client.get("/protected/")
    assert authenticated.status_code == 200

    client.cookies.clear()
    unauthenticated = client.get("/protected/")
    assert unauthenticated.status_code == 401
