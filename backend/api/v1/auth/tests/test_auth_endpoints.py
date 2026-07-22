"""Endpoint mechanics: cookies, rotation, revocation, CSRF, throttling."""

from __future__ import annotations

from typing import Any
from unittest import mock

import pytest
from django.conf import settings
from rest_framework.test import APIClient

from .conftest import link_token, login, register, verified_user

pytestmark = pytest.mark.django_db


def test_register_creates_the_account(client: APIClient, outbox: mock.MagicMock) -> None:
    response = register(client)

    assert response.status_code == 201
    assert response.json()["email"] == "new@example.com"
    assert response.json()["is_verified"] is False


def test_register_queues_the_verification_email(client: APIClient, outbox: mock.MagicMock) -> None:
    """Mail must leave the request path; a slow provider cannot stall signup."""
    register(client)

    assert outbox.delay.call_count == 1
    assert outbox.delay.call_args.kwargs["to"] == "new@example.com"


def test_register_refuses_a_duplicate_address(client: APIClient, outbox: mock.MagicMock) -> None:
    register(client)
    response = register(client)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_already_registered"


def test_verification_activates_the_account(client: APIClient, outbox: mock.MagicMock) -> None:
    register(client)
    token = link_token(outbox, settings.EMAIL_VERIFICATION_URL)

    response = client.post("/api/v1/auth/verify-email/", {"token": token}, format="json")

    assert response.status_code == 200
    assert response.json()["is_verified"] is True


def test_an_invalid_verification_token_is_refused(client: APIClient) -> None:
    response = client.post("/api/v1/auth/verify-email/", {"token": "nope"}, format="json")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_token"


def test_resend_verification_is_silent_about_unknown_addresses(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    response = client.post(
        "/api/v1/auth/resend-verification/", {"email": "ghost@example.com"}, format="json"
    )

    assert response.status_code == 204
    assert outbox.delay.call_count == 0


def test_login_sets_both_cookies_httponly(client: APIClient) -> None:
    verified_user()

    response = login(client)

    assert response.status_code == 200
    access = response.cookies["access"]
    refresh = response.cookies["refresh"]
    assert access["httponly"] is True
    assert refresh["httponly"] is True
    assert access["samesite"] == "Lax"
    assert refresh["samesite"] == "Lax"
    assert access["path"] == "/"
    assert refresh["path"] == settings.AUTH_COOKIE_REFRESH_PATH


def test_the_token_is_not_in_the_response_body(client: APIClient) -> None:
    """If the body carried the token, JavaScript could store it and the
    httpOnly cookie would be decorative."""
    verified_user()

    body: dict[str, Any] = login(client).json()

    assert "access" not in body
    assert "refresh" not in body


def test_login_refuses_an_unverified_account(client: APIClient) -> None:
    from django.contrib.auth import get_user_model

    get_user_model().objects.create_user(email="a@example.com", password="pw-supersecret-12345")

    response = login(client)

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "email_not_verified"


def test_login_refuses_a_wrong_password(client: APIClient) -> None:
    verified_user()

    response = client.post(
        "/api/v1/auth/login/", {"email": "a@example.com", "password": "wrong"}, format="json"
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"


def test_me_reads_the_access_cookie(client: APIClient) -> None:
    verified_user()
    login(client)

    response = client.get("/api/v1/auth/me/")

    assert response.status_code == 200
    assert response.json()["email"] == "a@example.com"


def test_me_is_anonymous_without_a_cookie(client: APIClient) -> None:
    assert client.get("/api/v1/auth/me/").status_code == 401


def test_refresh_rotates_the_refresh_token(client: APIClient) -> None:
    verified_user()
    login(client)
    original = client.cookies["refresh"].value

    response = client.post("/api/v1/auth/refresh/")

    assert response.status_code == 204
    assert response.cookies["refresh"].value != original, "the refresh token must rotate"
    assert response.cookies["access"].value != ""


def test_a_rotated_refresh_token_cannot_be_replayed(client: APIClient) -> None:
    """Blacklisting on rotation is what makes a stolen token detectable rather
    than silently valid for its full lifetime."""
    verified_user()
    login(client)
    stolen = client.cookies["refresh"].value
    client.post("/api/v1/auth/refresh/")

    client.cookies["refresh"] = stolen
    response = client.post("/api/v1/auth/refresh/")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_token"


def test_logout_clears_the_cookies_and_revokes_the_session(client: APIClient) -> None:
    verified_user()
    login(client)
    old_refresh = client.cookies["refresh"].value

    response = client.post("/api/v1/auth/logout/")

    assert response.status_code == 204
    assert response.cookies["access"].value == ""
    assert response.cookies["refresh"].value == ""

    client.cookies["refresh"] = old_refresh
    assert client.post("/api/v1/auth/refresh/").status_code == 401


def test_an_unsafe_request_without_a_csrf_token_is_rejected() -> None:
    """Both cookies are httpOnly, so the browser attaches them automatically on
    a cross-site form post. CSRF protection is the only thing standing there."""
    verified_user()
    strict = APIClient(enforce_csrf_checks=True)

    response = strict.post(
        "/api/v1/auth/login/",
        {"email": "a@example.com", "password": "pw-supersecret-12345"},
        format="json",
    )

    assert response.status_code == 403


def test_the_csrf_endpoint_issues_the_readable_token_cookie(client: APIClient) -> None:
    response = client.get("/api/v1/auth/csrf/")

    assert response.status_code == 204
    assert response.cookies["csrftoken"].value != ""


def test_change_password_requires_the_current_one(client: APIClient) -> None:
    verified_user()
    login(client)

    response = client.post(
        "/api/v1/auth/change-password/",
        {"current_password": "wrong", "new_password": "pw-anothersecret-1"},
        format="json",
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "invalid_credentials"


def test_change_password_succeeds_with_the_current_one(client: APIClient) -> None:
    user = verified_user()
    login(client)

    response = client.post(
        "/api/v1/auth/change-password/",
        {"current_password": "pw-supersecret-12345", "new_password": "pw-anothersecret-1"},
        format="json",
    )

    assert response.status_code == 204
    user.refresh_from_db()
    assert user.check_password("pw-anothersecret-1") is True


def test_forgot_password_returns_204_for_an_unknown_address(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    """An endpoint that answers differently for known and unknown addresses is
    an account-enumeration oracle."""
    response = client.post(
        "/api/v1/auth/forgot-password/", {"email": "ghost@example.com"}, format="json"
    )

    assert response.status_code == 204
    assert outbox.delay.call_count == 0


def test_forgot_password_returns_204_for_a_known_address_and_sends_mail(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    verified_user()

    response = client.post(
        "/api/v1/auth/forgot-password/", {"email": "a@example.com"}, format="json"
    )

    assert response.status_code == 204
    assert outbox.delay.call_count == 1


def test_reset_password_sets_the_new_password(client: APIClient, outbox: mock.MagicMock) -> None:
    user = verified_user()
    client.post("/api/v1/auth/forgot-password/", {"email": "a@example.com"}, format="json")
    token = link_token(outbox, settings.PASSWORD_RESET_URL)

    response = client.post(
        "/api/v1/auth/reset-password/",
        {"token": token, "new_password": "pw-anothersecret-1"},
        format="json",
    )

    assert response.status_code == 204
    user.refresh_from_db()
    assert user.check_password("pw-anothersecret-1") is True


def test_login_is_throttled_per_email(client: APIClient) -> None:
    """Unthrottled, this endpoint is an unmetered password oracle."""
    verified_user()

    statuses = [
        client.post(
            "/api/v1/auth/login/",
            {"email": "a@example.com", "password": "wrong"},
            format="json",
        ).status_code
        for _ in range(7)
    ]

    assert 429 in statuses, f"expected a throttled response, saw {statuses}"


def test_forgot_password_is_throttled(client: APIClient, outbox: mock.MagicMock) -> None:
    """Unthrottled, this endpoint is a free email cannon."""
    statuses = [
        client.post(
            "/api/v1/auth/forgot-password/", {"email": "a@example.com"}, format="json"
        ).status_code
        for _ in range(6)
    ]

    assert 429 in statuses, f"expected a throttled response, saw {statuses}"
