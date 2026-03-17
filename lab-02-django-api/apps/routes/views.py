"""ViewSets de la API REST para Stop y Route."""

from __future__ import annotations


from rest_framework import status
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from .models import Route, Stop
from .permissions import IsAdminOrReadOnly
from .serializers import RouteSerializer, StopNearbySerializer, StopSerializer


class StopViewSet(ModelViewSet):
    """
    CRUD completo de paradas + acción `nearby` para búsqueda por proximidad.

    El Router de DRF genera automáticamente:
      GET    /api/stops/          → list
      POST   /api/stops/          → create
      GET    /api/stops/{id}/     → retrieve
      PUT    /api/stops/{id}/     → update
      PATCH  /api/stops/{id}/     → partial_update
      DELETE /api/stops/{id}/     → destroy
      GET    /api/stops/nearby/   → nearby (acción extra)
    """

    queryset = Stop.objects.all()
    serializer_class = StopSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["zone", "is_active"]
    search_fields = ["code", "name"]
    ordering_fields = ["code", "name", "zone", "total_routes"]

    @action(detail=False, methods=["get"], url_path="nearby")
    def nearby(self, request: Request) -> Response:
        """
        Retorna paradas activas dentro de un radio desde un punto.

        Query params:
          lat    (float, requerido) — latitud del punto de origen
          lon    (float, requerido) — longitud del punto de origen
          radius (int, opcional)   — radio en metros, por defecto 500
        """
        lat = request.query_params.get("lat")
        lon = request.query_params.get("lon")
        radius = request.query_params.get("radius", 500)

        if lat is None or lon is None:
            return Response(
                {"detail": "Se requieren los parámetros 'lat' y 'lon'."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            lat = float(lat)
            lon = float(lon)
            radius = int(radius)
        except (TypeError, ValueError):
            return Response(
                {"detail": "'lat' y 'lon' deben ser numéricos; "
                 "'radius' debe ser entero."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        stops = Stop.nearby(lat=lat, lon=lon, radius_m=radius)
        serializer = StopNearbySerializer(stops, many=True)
        return Response({"count": stops.count(), "results": serializer.data})


class RouteViewSet(ModelViewSet):
    """CRUD completo de rutas de transporte."""

    queryset = Route.objects.prefetch_related("stops").all()
    serializer_class = RouteSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["is_active"]
    search_fields = ["code", "name", "origin", "destination"]
    ordering_fields = ["code", "name"]
