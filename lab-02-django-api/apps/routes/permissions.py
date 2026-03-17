"""Permisos personalizados para la API de routes."""

from __future__ import annotations

from rest_framework.permissions import BasePermission, \
    IsAuthenticatedOrReadOnly
from rest_framework.request import Request
from rest_framework.views import APIView

# Reutilizar el permiso estándar de DRF:
# lectura libre, escritura requiere autenticación.
# Se expone acá para centralizar las importaciones de permisos en la app.
ReadOnly = IsAuthenticatedOrReadOnly


class IsAdminOrReadOnly(BasePermission):
    """
    Lectura libre para cualquier request.
    Escritura (POST, PUT, PATCH, DELETE) solo para administradores.
    """

    def has_permission(self, request: Request, view: APIView) -> bool:
        if request.method in ("GET", "HEAD", "OPTIONS"):
            return True
        return bool(request.user and request.user.is_staff)
