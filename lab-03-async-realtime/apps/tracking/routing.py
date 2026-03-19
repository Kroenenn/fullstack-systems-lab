"""Enrutamiento WebSocket para la app tracking.

Este archivo es equivalente a urls.py pero para WebSockets.
Se importa en config/asgi.py dentro del URLRouter.
"""

from django.urls import re_path

from . import consumers

websocket_urlpatterns = [
    # Seguimiento de un vehículo específico
    # ws://localhost:8000/ws/tracking/bus-001/
    re_path(
        r"^ws/tracking/(?P<vehicle_id>[a-zA-Z0-9_-]+)/$",
        consumers.VehicleTrackingConsumer.as_asgi(),
    ),
    # Vista general de toda la flota
    # ws://localhost:8000/ws/fleet/
    re_path(
        r"^ws/fleet/$",
        consumers.FleetOverviewConsumer.as_asgi(),
    ),
]
