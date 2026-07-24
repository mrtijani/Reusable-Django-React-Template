"""Flat, user-scoped notification routes.

Not nested under an organization, unlike billing: a notification belongs to a
person and may carry no organization at all, so there is no slug to scope by.
"""

from django.urls import path

from .views import (
    MarkAllReadView,
    MarkReadView,
    NotificationListView,
    PreferencesView,
    UnreadCountView,
)

app_name = "notifications"

urlpatterns = [
    path("", NotificationListView.as_view(), name="list"),
    path("unread-count/", UnreadCountView.as_view(), name="unread-count"),
    path("read-all/", MarkAllReadView.as_view(), name="read-all"),
    path("preferences/", PreferencesView.as_view(), name="preferences"),
    path("<int:pk>/read/", MarkReadView.as_view(), name="mark-read"),
]
