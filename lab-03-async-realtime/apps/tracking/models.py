"""Modelos de seguimiento vehicular en tiempo real."""

from __future__ import annotations

from django.contrib.gis.db import models as gis_models
from django.db import models


class VehiclePosition(models.Model):
    """Posición registrada de un vehículo en un momento dado.

    Cada registro representa una lectura de telemetría recibida por MQTT.
    El campo `location` usa PostGIS para almacenar coordenadas geográficas
    y habilitar consultas espaciales (proximidad, área, etc.).
    """

    vehicle_id = models.CharField(
        max_length=50,
        db_index=True,
        help_text="Identificador único del vehículo (ej: bus-001).",
    )
    location = gis_models.PointField(
        geography=True,
        help_text="Posición geográfica (lon, lat) en SRID 4326.",
    )
    speed_kmh = models.FloatField(
        default=0.0,
        help_text="Velocidad en km/h al momento del registro.",
    )
    heading = models.FloatField(
        default=0.0,
        help_text="Dirección de movimiento en grados (0–360).",
    )
    timestamp = models.DateTimeField(
        help_text="Marca de tiempo reportada por el vehículo.",
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        help_text="Momento en que el sistema ingresó el registro.",
    )

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["vehicle_id", "-timestamp"]),
        ]

    def __str__(self) -> str:
        return f"{self.vehicle_id} @ {self.timestamp:%Y-%m-%d %H:%M:%S}"

    @classmethod
    def latest_positions(cls) -> models.QuerySet:
        """Retorna la posición más reciente de cada vehículo."""
        from django.db.models import OuterRef, Subquery

        latest_ts = (
            cls.objects.filter(vehicle_id=OuterRef("vehicle_id"))
            .order_by("-timestamp")
            .values("timestamp")[:1]
        )
        return cls.objects.filter(timestamp=Subquery(latest_ts)).order_by(
            "vehicle_id")
