"""Notification endpoints.

Every view here is scoped to request.user. There is no HasOrgPermission and no
billing.*-style permission: a notification belongs to a person, not to an
organization, so being authenticated as that person IS the authorization.

Views orchestrate; they decide nothing. Read/unread rules, preference defaults,
and scoping all live in domains/notifications/services.py.
"""

from __future__ import annotations

from typing import cast

from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework.request import Request
from rest_framework.response import Response

from api.v1.csrf import CsrfProtectedAPIView, CsrfProtectedGenericAPIView
from domains.accounts.models import User
from domains.notifications import services

from .serializers import (
    NotificationSerializer,
    PreferenceRowSerializer,
    PreferenceUpdateRequestSerializer,
    ReadAllResultSerializer,
    UnreadCountSerializer,
)


def _caller(request: Request) -> User:
    """Narrow request.user to the concrete model the domain is typed against.

    Safe wherever it is called: every view here requires authentication, so an
    AnonymousUser has already been turned into a 401 by the permission layer.
    """
    return cast(User, request.user)


class NotificationListView(CsrfProtectedGenericAPIView):
    """GET /api/v1/notifications/ — the caller's inbox, newest first."""

    serializer_class = NotificationSerializer

    @extend_schema(responses=NotificationSerializer(many=True))
    def get(self, request: Request) -> Response:
        # "true" only — an absent or any other value means "everything", so a
        # stray ?unread=0 cannot accidentally hide read notifications.
        unread_only = request.query_params.get("unread") == "true"
        queryset = services.list_notifications(
            recipient=_caller(request), unread_only=unread_only
        ).select_related("organization")

        page = self.paginate_queryset(queryset)
        serializer = NotificationSerializer(page, many=True)
        return self.get_paginated_response(serializer.data)


class UnreadCountView(CsrfProtectedAPIView):
    """GET /api/v1/notifications/unread-count/ — what the bell badge polls."""

    @extend_schema(responses=UnreadCountSerializer)
    def get(self, request: Request) -> Response:
        return Response({"unread": services.unread_count(recipient=_caller(request))})


class MarkReadView(CsrfProtectedAPIView):
    """POST /api/v1/notifications/<pk>/read/"""

    @extend_schema(request=None, responses=NotificationSerializer)
    def post(self, request: Request, pk: int) -> Response:
        notification = services.mark_read(
            recipient=_caller(request), notification_id=pk, now=timezone.now()
        )
        if notification is None:
            # 404 for "not yours" as well as "does not exist": a 403 would
            # confirm the id belongs to somebody.
            return Response({"error": {"code": "not_found", "message": "Not found."}}, status=404)
        return Response(NotificationSerializer(notification).data)


class MarkAllReadView(CsrfProtectedAPIView):
    """POST /api/v1/notifications/read-all/"""

    @extend_schema(request=None, responses=ReadAllResultSerializer)
    def post(self, request: Request) -> Response:
        updated = services.mark_all_read(recipient=_caller(request), now=timezone.now())
        return Response({"updated": updated})


class PreferencesView(CsrfProtectedAPIView):
    """GET/PUT /api/v1/notifications/preferences/ — the category x channel matrix."""

    @extend_schema(responses=PreferenceRowSerializer(many=True))
    def get(self, request: Request) -> Response:
        matrix = services.preferences_matrix(recipient=_caller(request))
        return Response(PreferenceRowSerializer(matrix, many=True).data)

    @extend_schema(
        request=PreferenceUpdateRequestSerializer,
        responses=PreferenceRowSerializer(many=True),
    )
    def put(self, request: Request) -> Response:
        payload = PreferenceUpdateRequestSerializer(data=request.data)
        payload.is_valid(raise_exception=True)

        caller = _caller(request)
        for row in payload.validated_data["preferences"]:
            services.set_preference(
                recipient=caller,
                category=row["category"],
                channel=row["channel"],
                enabled=row["enabled"],
            )

        # The full merged grid comes back, so the client never has to guess how
        # its partial update combined with the defaults.
        matrix = services.preferences_matrix(recipient=caller)
        return Response(PreferenceRowSerializer(matrix, many=True).data)
