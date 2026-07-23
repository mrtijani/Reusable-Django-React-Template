"""Auth endpoints.

Each view does four things and nothing else: validate the payload's shape, call
one domain service, translate a domain error to HTTP, and manage cookies. There
is no account rule in this file — every one of them lives in
domains/accounts/services.py and is unit-tested there with fakes.
"""

from __future__ import annotations

import logging
from typing import cast

from django.conf import settings
from django.utils import timezone
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from domains.access.services import resolve_permissions
from domains.accounts import services
from domains.accounts.errors import (
    EmailAlreadyRegistered,
    EmailNotVerified,
    InvalidCredentials,
    InvalidToken,
)
from domains.accounts.models import User
from domains.organizations import services as org_services
from domains.organizations.models import Membership
from integrations.email.queued import QueuedEmailSender

from ..csrf import CsrfProtectedAPIView
from ..throttling import (
    LoginEmailThrottle,
    LoginIpThrottle,
    PasswordResetEmailThrottle,
    PasswordResetIpThrottle,
    RegisterEmailThrottle,
    RegisterIpThrottle,
    VerificationEmailThrottle,
    VerificationIpThrottle,
)
from .cookies import clear_auth_cookies, set_auth_cookies
from .exceptions import (
    EmailAlreadyRegisteredError,
    EmailNotVerifiedError,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    InvalidTokenError,
    WrongCurrentPasswordError,
)
from .registration import register_with_organization
from .serializers import (
    ChangePasswordSerializer,
    EmailSerializer,
    LoginSerializer,
    RegisterSerializer,
    ResetPasswordSerializer,
    TokenSerializer,
    user_payload,
)
from .sessions import revoke_all_sessions

logger = logging.getLogger(__name__)


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfTokenView(APIView):
    """Issue the readable csrftoken cookie the frontend echoes as X-CSRFToken.

    Django only sets that cookie when a view asks for the token, so without this
    endpoint a first-visit login has nothing to send and is rejected.
    """

    permission_classes = [AllowAny]
    authentication_classes: list[type] = []

    def get(self, request: Request) -> Response:
        return Response(status=status.HTTP_204_NO_CONTENT)


class RegisterView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [RegisterIpThrottle, RegisterEmailThrottle]

    def post(self, request: Request) -> Response:
        payload = RegisterSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            result = register_with_organization(
                email=payload.validated_data["email"],
                password=payload.validated_data["password"],
                first_name=payload.validated_data["first_name"],
                last_name=payload.validated_data["last_name"],
                organization_name=payload.validated_data["organization_name"],
                send_email=QueuedEmailSender(),
                now=timezone.now(),
                verification_url=settings.EMAIL_VERIFICATION_URL,
            )
        except EmailAlreadyRegistered as exc:
            raise EmailAlreadyRegisteredError from exc
        return Response(user_payload(result.user), status=status.HTTP_201_CREATED)


class VerifyEmailView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [VerificationIpThrottle]

    def post(self, request: Request) -> Response:
        payload = TokenSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            user = services.verify_email(
                raw_token=payload.validated_data["token"], now=timezone.now()
            )
        except InvalidToken as exc:
            raise InvalidTokenError from exc
        return Response(user_payload(user))


class ResendVerificationView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [VerificationIpThrottle, VerificationEmailThrottle]

    def post(self, request: Request) -> Response:
        payload = EmailSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        services.resend_verification(
            email=payload.validated_data["email"],
            send_email=QueuedEmailSender(),
            now=timezone.now(),
            verification_url=settings.EMAIL_VERIFICATION_URL,
        )
        # Always 204. Any other answer tells the caller whether the address is
        # registered and unverified.
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [LoginIpThrottle, LoginEmailThrottle]

    def post(self, request: Request) -> Response:
        payload = LoginSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        email = payload.validated_data["email"]
        try:
            user = services.authenticate(email=email, password=payload.validated_data["password"])
        except EmailNotVerified as exc:
            raise EmailNotVerifiedError from exc
        except InvalidCredentials as exc:
            # Enough context to alert on a credential-stuffing run, and never
            # the attempted password.
            logger.warning("failed login: email=%s ip=%s", email, request.META.get("REMOTE_ADDR"))
            raise InvalidCredentialsError from exc

        refresh = RefreshToken.for_user(user)
        response = Response(user_payload(user))
        # The tokens go in cookies only. Returning them in the body would let
        # JavaScript store them and defeat the httpOnly choice entirely.
        return set_auth_cookies(response, access=str(refresh.access_token), refresh=str(refresh))


class LogoutView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    # No authentication, deliberately. The view reads the refresh cookie itself
    # and needs no authenticated user. Inheriting CookieJWTAuthentication would
    # make DRF reject an EXPIRED access cookie during perform_authentication,
    # before post() ever runs — so the refresh token would never be blacklisted
    # and the cookies would never be cleared. Logging out with a stale access
    # token is the most common real logout, not an edge case.
    authentication_classes: list[type] = []

    def post(self, request: Request) -> Response:
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH_NAME)
        if raw:
            try:
                # The stub types RefreshToken's first argument as Token | None,
                # but simplejwt's runtime signature takes the encoded string —
                # that is the only way to rehydrate a token from a cookie.
                RefreshToken(raw).blacklist()  # type: ignore[arg-type]
            except TokenError:
                # Already expired or blacklisted. Logging out twice is not an
                # error, and the cookies still need clearing.
                logger.info("logout presented a refresh token that was already invalid")
        return clear_auth_cookies(Response(status=status.HTTP_204_NO_CONTENT))


class RefreshView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []

    def post(self, request: Request) -> Response:
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH_NAME)
        if not raw:
            raise InvalidRefreshTokenError

        # simplejwt's own serializer performs the rotation and blacklisting
        # configured in SIMPLE_JWT, so that policy is expressed once, in
        # settings, rather than reimplemented here.
        serializer = TokenRefreshSerializer(data={"refresh": raw})
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidRefreshTokenError from exc

        response = Response(status=status.HTTP_204_NO_CONTENT)
        return set_auth_cookies(
            response,
            access=serializer.validated_data["access"],
            refresh=serializer.validated_data["refresh"],
        )


class MeView(APIView):
    """The current session: the user, their organizations, and what they may do.

    Safe method only, so no CSRF token is required.
    """

    permission_classes = [IsAuthenticated]

    def get(self, request: Request) -> Response:
        # IsAuthenticated has already excluded AnonymousUser; the cast tells
        # mypy what the permission class guarantees at runtime.
        user = cast(User, request.user)
        slug = request.query_params.get("organization")
        membership = _active_membership(user, slug)

        if membership is None:
            return Response(user_payload(user))

        permissions = resolve_permissions(user=user, organization=membership.organization)
        return Response(
            user_payload(
                user,
                organization=membership.organization,
                permissions=permissions,
            )
        )


def _active_membership(user: User, slug: str | None) -> Membership | None:
    """The membership this session is scoped to, or None.

    An explicitly requested organization the user does not belong to is a 404
    rather than a 403, matching HasOrgPermission: a 403 would confirm the
    organization exists. Deciding that 404 stays here, in the delivery layer;
    domains.organizations.services.active_membership only reports absence.
    """
    membership = org_services.active_membership(user=user, slug=slug)
    if slug is not None and membership is None:
        raise NotFound("No such organization.")
    return membership


class ChangePasswordView(CsrfProtectedAPIView):
    permission_classes = [IsAuthenticated]

    def post(self, request: Request) -> Response:
        payload = ChangePasswordSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            services.change_password(
                # IsAuthenticated has already excluded AnonymousUser; the cast
                # tells mypy what the permission class guarantees at runtime.
                user=cast(User, request.user),
                current_password=payload.validated_data["current_password"],
                new_password=payload.validated_data["new_password"],
            )
        except InvalidCredentials as exc:
            # 400, not 401: the caller is authenticated. Their session is fine;
            # the field they typed is wrong. A 401 here would make the frontend
            # attempt a token refresh for a form validation failure.
            raise WrongCurrentPasswordError from exc

        # A password change gets the same session revocation as a reset: the
        # usual reason someone changes a password is that they suspect it is
        # compromised, and leaving other devices signed in would not address
        # that. The difference is the outcome for THIS device — the caller
        # proved knowledge of the current password, so they are re-issued a
        # fresh session rather than being kicked out of the form they just
        # submitted. Order matters: revoke first, then mint, or the new token
        # would be revoked along with the old ones.
        user = cast(User, request.user)
        revoke_all_sessions(user)
        refresh = RefreshToken.for_user(user)
        response = Response(status=status.HTTP_204_NO_CONTENT)
        return set_auth_cookies(response, access=str(refresh.access_token), refresh=str(refresh))


class ForgotPasswordView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [PasswordResetIpThrottle, PasswordResetEmailThrottle]

    def post(self, request: Request) -> Response:
        payload = EmailSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        services.request_password_reset(
            email=payload.validated_data["email"],
            send_email=QueuedEmailSender(),
            now=timezone.now(),
            reset_url=settings.PASSWORD_RESET_URL,
        )
        # Always 204, for known and unknown addresses alike.
        return Response(status=status.HTTP_204_NO_CONTENT)


class ResetPasswordView(CsrfProtectedAPIView):
    permission_classes = [AllowAny]
    authentication_classes: list[type] = []
    throttle_classes = [PasswordResetIpThrottle]

    def post(self, request: Request) -> Response:
        payload = ResetPasswordSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        try:
            user = services.reset_password(
                raw_token=payload.validated_data["token"],
                new_password=payload.validated_data["new_password"],
                now=timezone.now(),
            )
        except InvalidToken as exc:
            raise InvalidTokenError from exc
        # A reset must end EVERY session, not just this browser's. Clearing the
        # cookies alone would leave a stolen refresh token working for its full
        # lifetime, which defeats the point of resetting.
        revoke_all_sessions(user)
        return clear_auth_cookies(Response(status=status.HTTP_204_NO_CONTENT))
