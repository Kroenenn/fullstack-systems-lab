"""Endpoints REST para historial y estado de posiciones vehiculares."""

from __future__ import annotations

from django_filters.rest_framework import DjangoFilterBackend
from rest_framework import filters
from rest_framework.decorators import action
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

from .models import VehiclePosition
from .serializers import VehiclePositionCreateSerializer, \
    VehiclePositionSerializer


class VehiclePositionViewSet(ModelViewSet):
    """CRUD y endpoints especiales para posiciones vehiculares."""

    queryset = VehiclePosition.objects.all()
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_fields = ["vehicle_id"]
    ordering_fields = ["timestamp", "created_at"]
    ordering = ["-timestamp"]

    def get_serializer_class(self):
        if self.action == "create":
            return VehiclePositionCreateSerializer
        return VehiclePositionSerializer

    @action(detail=False, methods=["get"], url_path="latest")
    def latest(self, request: Request) -> Response:
        """Retorna la posición más reciente de cada vehículo activo."""
        positions = VehiclePosition.latest_positions()
        serializer = VehiclePositionSerializer(positions, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=["get"],
            url_path="history/(?P<vehicle_id>[^/.]+)")
    def history(self, request: Request, vehicle_id: str) -> Response:
        """Retorna el historial de posiciones de un vehículo específico."""
        limit = min(int(request.query_params.get("limit", 100)), 500)
        positions = (
            VehiclePosition.objects.filter(vehicle_id=vehicle_id)
            .order_by("-timestamp")[:limit]
        )
        serializer = VehiclePositionSerializer(positions, many=True)
        return Response({"vehicle_id": vehicle_id,
                         "count": len(serializer.data),
                         "results": serializer.data})
