"""Factories con factory-boy para los modelos Stop y Route."""

from __future__ import annotations

import factory
from django.contrib.gis.geos import Point

from apps.routes.models import Route, Stop, Zone


class StopFactory(factory.django.DjangoModelFactory):
    """
    Factory para Stop. Genera paradas en el área metropolitana de San José.

    El PointField requiere un LazyAttribute porque factory_boy no conoce
    el tipo Point de GeoDjango — se construye explícitamente con lon, lat.
    """

    class Meta:
        model = Stop

    code = factory.Sequence(lambda n: f"STP{n:03d}")
    name = factory.Sequence(lambda n: f"Parada de prueba {n}")
    # Coordenadas dentro del área metropolitana de San José (lon, lat)
    location = factory.LazyAttribute(
        lambda _: Point(-84.0875, 9.9347, srid=4326)
    )
    zone = Zone.CENTRO
    total_routes = 3
    is_active = True


class StopNorteFactory(StopFactory):
    """Stop en zona norte — útil para tests de filtros geográficos."""

    zone = Zone.NORTE
    location = factory.LazyAttribute(
        lambda _: Point(-84.0789, 9.9612, srid=4326)
    )


class StopFarFactory(StopFactory):
    """Stop lejana — fuera del radio estándar de búsqueda de proximidad."""

    zone = Zone.SUR
    location = factory.LazyAttribute(
        lambda _: Point(-84.0500, 9.8800, srid=4326)
    )


class RouteFactory(factory.django.DjangoModelFactory):
    class Meta:
        model = Route

    code = factory.Sequence(lambda n: f"RTA{n:03d}")
    name = factory.Sequence(lambda n: f"Ruta de prueba {n}")
    origin = "Terminal Central"
    destination = "Destino de prueba"
    is_active = True
