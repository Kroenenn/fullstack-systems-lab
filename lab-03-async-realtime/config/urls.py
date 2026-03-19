"""Configuración de URLs raíz."""

from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/tracking/", include("apps.tracking.urls")),
]
