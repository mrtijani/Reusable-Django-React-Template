"""OpenAPI generation, established once so later phases inherit it."""

from __future__ import annotations

from rest_framework.test import APIClient


def test_the_schema_endpoint_serves_an_openapi_document() -> None:
    response = APIClient().get("/api/v1/schema/", HTTP_ACCEPT="application/vnd.oai.openapi+json")

    assert response.status_code == 200
    document = response.json()
    assert document["openapi"].startswith("3.")
    assert "/api/v1/health/" in document["paths"]


def test_the_docs_endpoint_is_served() -> None:
    response = APIClient().get("/api/v1/docs/")

    assert response.status_code == 200


def test_list_endpoints_are_paginated_by_default() -> None:
    """Pagination came with Phase 1's REST_FRAMEWORK block; assert it, so a
    later edit that drops it fails here rather than in production."""
    from django.conf import settings

    assert (
        settings.REST_FRAMEWORK["DEFAULT_PAGINATION_CLASS"]
        == "rest_framework.pagination.PageNumberPagination"
    )
    assert settings.REST_FRAMEWORK["PAGE_SIZE"] == 25
