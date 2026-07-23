"""Routes for the organizations surface."""

from django.urls import include, path

from .views import (
    MemberInviteView,
    MemberListView,
    MemberRemoveView,
    MemberRoleView,
    OrganizationDetailView,
    OrganizationListCreateView,
    PermissionCatalogueView,
    RoleDetailView,
    RoleListView,
)

app_name = "orgs"

# `permissions/` is declared before `<slug:slug>/` on purpose: Django matches in
# order, and the slug pattern would otherwise swallow the literal path — the
# catalogue endpoint would become a lookup for an organization named
# "permissions", which every caller would see as a 404.
urlpatterns = [
    path("", OrganizationListCreateView.as_view(), name="list-create"),
    path("permissions/", PermissionCatalogueView.as_view(), name="permission-catalogue"),
    path("<slug:slug>/", OrganizationDetailView.as_view(), name="detail"),
    path("<slug:slug>/members/", MemberListView.as_view(), name="member-list"),
    path("<slug:slug>/members/invite/", MemberInviteView.as_view(), name="member-invite"),
    path("<slug:slug>/members/<int:user_id>/", MemberRemoveView.as_view(), name="member-remove"),
    path(
        "<slug:slug>/members/<int:user_id>/role/",
        MemberRoleView.as_view(),
        name="member-role",
    ),
    path("<slug:slug>/roles/", RoleListView.as_view(), name="role-list"),
    path("<slug:slug>/roles/<int:role_id>/", RoleDetailView.as_view(), name="role-detail"),
    path("<slug:slug>/billing/", include("api.v1.billing.org_urls")),
]
