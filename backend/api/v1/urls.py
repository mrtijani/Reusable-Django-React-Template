from django.urls import include, path

from .views import HealthView

app_name = "v1"

urlpatterns = [
    path("health/", HealthView.as_view(), name="health"),
    path("auth/", include("api.v1.auth.urls")),
    path("orgs/", include("api.v1.orgs.urls")),
    path("billing/", include("api.v1.billing.urls")),
    path("notifications/", include("api.v1.notifications.urls")),
]
