"""Root URL configuration for DocSpace."""

import logging

from django.contrib import admin
from django.db import connection
from django.http import JsonResponse
from django.urls import include, path

logger = logging.getLogger("django")


def health_check(request):
    """Lightweight readiness endpoint for Railway health checks."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            cursor.fetchone()
    except Exception:
        logger.exception("Health check database query failed")
        return JsonResponse({"status": "error", "database": "unavailable"}, status=503)
    return JsonResponse({"status": "ok", "database": "connected"})


urlpatterns = [
    path("health/", health_check, name="health"),
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("documents.urls")),
]
