"""Registro de modelos en el panel de administración de Django."""

from __future__ import annotations

from django.contrib.gis import admin

from .models import Route, Stop


@admin.register(Stop)
class StopAdmin(admin.GISModelAdmin):
    list_display = ["code", "name", "zone", "total_routes", "is_active"]
    list_filter = ["zone", "is_active"]
    search_fields = ["code", "name"]
    ordering = ["code"]


@admin.register(Route)
class RouteAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "origin", "destination", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["code", "name", "origin", "destination"]
    filter_horizontal = ["stops"]
    ordering = ["code"]
