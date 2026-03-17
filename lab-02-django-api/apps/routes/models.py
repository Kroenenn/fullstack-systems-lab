"""Modelos de la app routes: paradas y rutas de transporte público."""

from __future__ import annotations

from django.contrib.gis.db import models
from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point
from django.contrib.gis.measure import D


class Zone(models.TextChoices):
    NORTE = "norte", "Norte"
    SUR = "sur", "Sur"
    CENTRO = "centro", "Centro"
    ESTE = "este", "Este"
    OESTE = "oeste", "Oeste"


class Stop(models.Model):
    """
    Parada de transporte público.

    El campo `location` usa PointField con SRID 4326 (WGS84), el sistema de
    coordenadas estándar de GPS y GTFS. Almacenar la ubicación como un tipo
    geométrico nativo permite a PostGIS ejecutar consultas espaciales con
    índices GiST, evitando recorrer toda la tabla para cálculos de proximidad.
    """

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=200)
    location = models.PointField(srid=4326)
    zone = models.CharField(max_length=20,
                            choices=Zone.choices, default=Zone.CENTRO)
    total_routes = models.PositiveSmallIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]
        indexes = [
            # Índice espacial GiST — requerido para
            # consultas de proximidad eficientes.
            models.Index(fields=["location"], name="stop_location_gist"),
            models.Index(fields=["is_active"], name="stop_is_active_idx"),
            models.Index(fields=["zone"], name="stop_zone_idx"),
        ]

    def __str__(self) -> str:
        return f"[{self.code}] {self.name}"

    @classmethod
    def nearby(cls, lat: float,
               lon: float, radius_m: int = 500) -> models.QuerySet:
        """
        Retorna paradas activas dentro de un radio en metros desde un punto.

        Usa ST_DWithin internamente, que aprovecha
        el índice GiST para descartar
        regiones geográficas antes de calcular distancias exactas.
        """
        point = Point(lon, lat, srid=4326)
        return (
            cls.objects.filter(is_active=True,
                               location__distance_lte=(point, D(m=radius_m)))
            .annotate(distance=Distance("location", point))
            .order_by("distance")
        )


class Route(models.Model):
    """
    Ruta de transporte público.

    El campo `path` es opcional: almacena el trazado geográfico de la ruta
    como una LineString. Cuando está disponible, permite consultas como
    intersección con zonas geográficas o visualización en mapas.
    """

    code = models.CharField(max_length=20, unique=True)
    name = models.CharField(max_length=200)
    origin = models.CharField(max_length=200)
    destination = models.CharField(max_length=200)
    path = models.LineStringField(srid=4326, null=True, blank=True)
    stops = models.ManyToManyField(Stop, related_name="routes", blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["code"]
        indexes = [
            models.Index(fields=["is_active"], name="route_is_active_idx"),
        ]

    def __str__(self) -> str:
        return f"[{self.code}] {self.origin} → {self.destination}"
