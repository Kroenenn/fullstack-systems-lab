"""Consultas espaciales adicionales sobre los modelos de routes."""

from __future__ import annotations

from django.contrib.gis.db.models.functions import Distance
from django.contrib.gis.geos import Point, Polygon
from django.db.models import QuerySet

from .models import Route, Stop


def stops_within_bbox(
    min_lat: float,
    min_lon: float,
    max_lat: float,
    max_lon: float,
    active_only: bool = True,
) -> QuerySet[Stop]:
    """
    Retorna paradas dentro de un bounding box (rectángulo geográfico).

    Útil para cargar paradas visibles en un viewport de mapa sin calcular
    distancias exactas — más eficiente que un radio en áreas rectangulares.
    """
    bbox = Polygon.from_bbox((min_lon, min_lat, max_lon, max_lat))
    qs = Stop.objects.filter(location__within=bbox)
    if active_only:
        qs = qs.filter(is_active=True)
    return qs.order_by("code")


def nearest_stops(lat: float, lon: float, limit: int = 5) -> QuerySet[Stop]:
    """
    Retorna las `limit` paradas más cercanas a un punto, sin límite de radio.

    A diferencia de Stop.nearby(), no filtra por distancia máxima —
    siempre retorna exactamente `limit` resultados ordenados por proximidad.
    """
    point = Point(lon, lat, srid=4326)
    return (
        Stop.objects.filter(is_active=True)
        .annotate(distance=Distance("location", point))
        .order_by("distance")[:limit]
    )


def routes_serving_stop(
    stop_code: str, active_only: bool = True
) -> QuerySet[Route]:
    """
    Retorna todas las rutas que pasan por una parada dado su código.
    """
    qs = Route.objects.filter(stops__code=stop_code).distinct()
    if active_only:
        qs = qs.filter(is_active=True)
    return qs.order_by("code")
