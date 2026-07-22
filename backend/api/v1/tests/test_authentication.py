"""The token lives in an httpOnly cookie, so this class is what makes DRF find it.

Because JavaScript cannot read an httpOnly cookie, it also cannot set an
Authorization header — which is exactly why this class exists and why CSRF
protection (Task 8) becomes mandatory alongside it.
"""

from __future__ import annotations

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.test import APIRequestFactory
from rest_framework_simplejwt.tokens import RefreshToken

from api.v1.authentication import CookieJWTAuthentication

pytestmark = pytest.mark.django_db

User = get_user_model()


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
