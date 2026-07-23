"""Endpoint mechanics: cookies, rotation, revocation, CSRF, throttling."""

from __future__ import annotations

import datetime as dt
from typing import Any
from unittest import mock

import pytest
from django.conf import settings
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from .conftest import link_token, login, register, verified_user

pytestmark = pytest.mark.django_db


def test_register_creates_the_account(client: APIClient, outbox: mock.MagicMock) -> None:
    response = register(client)

    assert response.status_code == 201
    assert response.json()["email"] == "new@example.com"
    assert response.json()["first_name"] == "Ada"
    assert response.json()["last_name"] == "Lovelace"
    assert response.json()["is_verified"] is False


def test_register_requires_a_first_name(client: APIClient) -> None:
    response = register(client, first_name="")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


def test_register_requires_a_last_name(client: APIClient) -> None:
    response = register(client, last_name="")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


def test_register_requires_an_organization_name(client: APIClient) -> None:
    response = register(client, organization_name="")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


def test_register_rejects_a_whitespace_only_organization_name(client: APIClient) -> None:
    response = register(client, organization_name="   ")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "validation_error"


def test_register_queues_the_verification_email(
    client: APIClient, outbox: mock.MagicMock, django_capture_on_commit_callbacks: Any
) -> None:
    """Mail must leave the request path; a slow provider cannot stall signup.

    Registration defers the send to transaction.on_commit (see
    api/v1/auth/registration.py) so a rolled-back registration can never have
    already queued a verification email. django_capture_on_commit_callbacks
    runs those deferred callbacks without needing a real commit, which a
    single test transaction never performs.
    """
    with django_capture_on_commit_callbacks(execute=True):
        register(client)

    assert outbox.delay.call_count == 1
    assert outbox.delay.call_args.kwargs["to"] == "new@example.com"


def test_register_refuses_a_duplicate_address(client: APIClient, outbox: mock.MagicMock) -> None:
    register(client)
    response = register(client)

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "email_already_registered"


def test_verification_activates_the_account(
    client: APIClient, outbox: mock.MagicMock, django_capture_on_commit_callbacks: Any
) -> None:
    with django_capture_on_commit_callbacks(execute=True):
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


def test_logout_works_when_the_access_token_has_expired(client: APIClient) -> None:
    """The commonest real logout: the tab sat open past the access lifetime.

    If LogoutView authenticated, DRF would reject the expired access cookie in
    perform_authentication and post() would never run — so the refresh token
    would stay valid and the cookies would stay set. Note that the expiry is
    forced with simplejwt's own set_exp() rather than override_settings:
    ACCESS_TOKEN_LIFETIME is read at class scope on import, so overriding the
    setting afterwards has no effect on the token that gets minted.
    """
    verified_user()
    login(client)
    old_refresh = client.cookies["refresh"].value

    # The stub types the first argument as Token | None; simplejwt's runtime
    # signature takes the encoded string. Same compromise as LogoutView.
    expired = AccessToken(client.cookies["access"].value)  # type: ignore[arg-type]
    expired.set_exp(
        from_time=timezone.now() - dt.timedelta(days=1),
        lifetime=dt.timedelta(minutes=1),
    )
    client.cookies["access"] = str(expired)

    response = client.post("/api/v1/auth/logout/")

    assert response.status_code == 204, "an expired access token must not block logout"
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


def test_reset_password_revokes_sessions_on_other_devices(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    """A reset that leaves a stolen refresh token working has done nothing.

    `other` stands in for the attacker's device: it holds a refresh token issued
    before the reset and never touches the reset request.
    """
    verified_user()
    other = APIClient()
    login(other)
    stolen = other.cookies["refresh"].value

    client.post("/api/v1/auth/forgot-password/", {"email": "a@example.com"}, format="json")
    token = link_token(outbox, settings.PASSWORD_RESET_URL)
    response = client.post(
        "/api/v1/auth/reset-password/",
        {"token": token, "new_password": "pw-anothersecret-1"},
        format="json",
    )

    assert response.status_code == 204
    other.cookies["refresh"] = stolen
    assert other.post("/api/v1/auth/refresh/").status_code == 401


def test_reset_password_revokes_a_rotated_refresh_token(
    client: APIClient, outbox: mock.MagicMock
) -> None:
    """Revocation must survive rotation, not just cover the token first issued.

    `ROTATE_REFRESH_TOKENS = True` means a refresh token that has never been
    used to refresh is the unusual case in production — most sessions rotate
    at least once. `revoke_all_sessions` blacklists whatever is in
    OutstandingToken at the moment it runs, so if a rotated-in token were ever
    missing from that table, this is the test that would catch it: without the
    rotation step below, `other`'s original, never-rotated token would still
    be correctly rejected even if rotation-created tokens escaped revocation
    entirely, and the test would pass for the wrong reason.
    """
    verified_user()
    other = APIClient()
    login(other)

    # Rotate at least once, so the token `other` holds afterwards was created
    # by ROTATE_REFRESH_TOKENS, not by login.
    rotate_response = other.post("/api/v1/auth/refresh/")
    assert rotate_response.status_code == 204
    rotated = other.cookies["refresh"].value

    client.post("/api/v1/auth/forgot-password/", {"email": "a@example.com"}, format="json")
    token = link_token(outbox, settings.PASSWORD_RESET_URL)
    response = client.post(
        "/api/v1/auth/reset-password/",
        {"token": token, "new_password": "pw-anothersecret-1"},
        format="json",
    )

    assert response.status_code == 204
    other.cookies["refresh"] = rotated
    assert other.post("/api/v1/auth/refresh/").status_code == 401


def test_change_password_revokes_other_devices_but_keeps_this_one(client: APIClient) -> None:
    """Changing a password usually means the old one is suspected compromised,
    so other devices are evicted — but the caller proved the current password
    and is re-issued a session rather than being logged out of their own form."""
    verified_user()
    other = APIClient()
    login(other)
    stolen = other.cookies["refresh"].value
    login(client)

    response = client.post(
        "/api/v1/auth/change-password/",
        {"current_password": "pw-supersecret-12345", "new_password": "pw-anothersecret-1"},
        format="json",
    )

    assert response.status_code == 204
    assert client.get("/api/v1/auth/me/").status_code == 200, "the caller stays signed in"
    # /me/ only proves the OLD access cookie still works — access tokens are
    # never blacklisted, so that would pass even if the caller's own refresh
    # token were revoked without a replacement being minted. Exercising the
    # refresh endpoint is what proves a genuinely usable refresh cookie was
    # re-issued alongside the revocation.
    assert client.post("/api/v1/auth/refresh/").status_code == 204, (
        "the caller must be re-issued a working refresh cookie, not just keep an old access token"
    )

    other.cookies["refresh"] = stolen
    assert other.post("/api/v1/auth/refresh/").status_code == 401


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
