"""Tests de modelos y consultas espaciales."""

from __future__ import annotations

import pytest
from django.contrib.gis.geos import Point

from apps.routes.geospatial import (
    nearest_stops,
    routes_serving_stop,
    stops_within_bbox,
)
from apps.routes.models import Stop

from .factories import RouteFactory, StopFactory, \
    StopFarFactory, StopNorteFactory


@pytest.mark.django_db
class TestStopModel:
    def test_str_representation(self) -> None:
        stop = StopFactory(code="STP001", name="Terminal Central")
        assert str(stop) == "[STP001] Terminal Central"

    def test_code_is_unique(self) -> None:
        from django.db import IntegrityError

        StopFactory(code="UNIQUE01")
        with pytest.raises(IntegrityError):
            StopFactory(code="UNIQUE01")

    def test_default_is_active(self) -> None:
        stop = StopFactory()
        assert stop.is_active is True


@pytest.mark.django_db
class TestStopNearby:
    """
    Tests para Stop.nearby() — búsqueda por radio desde un punto.

    El punto de referencia es Terminal Central (9.9347, -84.0875).
    StopFactory crea paradas en esa misma ubicación (distancia 0m).
    StopFarFactory crea paradas a ~9km de distancia.
    """

    def test_nearby_returns_stops_within_radius(self) -> None:
        close = StopFactory()
        StopFarFactory()
        results = Stop.nearby(lat=9.9347, lon=-84.0875, radius_m=500)
        assert close in results

    def test_nearby_excludes_stops_outside_radius(self) -> None:
        far = StopFarFactory()
        results = Stop.nearby(lat=9.9347, lon=-84.0875, radius_m=500)
        assert far not in results

    def test_nearby_excludes_inactive_stops(self) -> None:
        StopFactory(is_active=False)
        results = Stop.nearby(lat=9.9347, lon=-84.0875, radius_m=500)
        assert results.count() == 0

    def test_nearby_annotates_distance(self) -> None:
        StopFactory()
        results = Stop.nearby(lat=9.9347, lon=-84.0875, radius_m=500)
        assert hasattr(results.first(), "distance")

    def test_nearby_ordered_by_distance(self) -> None:
        StopFactory(location=Point(-84.0875, 9.9347, srid=4326))
        StopNorteFactory()
        results = Stop.nearby(lat=9.9347, lon=-84.0875, radius_m=5000)
        distances = [r.distance.m for r in results]
        assert distances == sorted(distances)


@pytest.mark.django_db
class TestGeospatialFunctions:
    def test_stops_within_bbox_returns_stops_inside(self) -> None:
        stop = StopFactory()
        results = stops_within_bbox(
            min_lat=9.90, min_lon=-84.15,
            max_lat=9.96, max_lon=-84.05,
        )
        assert stop in results

    def test_stops_within_bbox_excludes_stops_outside(self) -> None:
        far = StopFarFactory()
        results = stops_within_bbox(
            min_lat=9.93, min_lon=-84.10,
            max_lat=9.96, max_lon=-84.07,
        )
        assert far not in results

    def test_stops_within_bbox_excludes_inactive(self) -> None:
        StopFactory(is_active=False)
        results = stops_within_bbox(
            min_lat=9.90, min_lon=-84.15,
            max_lat=9.96, max_lon=-84.05,
        )
        assert results.count() == 0

    def test_nearest_stops_returns_limit(self) -> None:
        StopFactory.create_batch(5)
        results = nearest_stops(lat=9.9347, lon=-84.0875, limit=3)
        assert len(list(results)) == 3

    def test_routes_serving_stop(self) -> None:
        stop = StopFactory(code="STP_REF")
        route = RouteFactory()
        route.stops.add(stop)
        results = routes_serving_stop("STP_REF")
        assert route in results

    def test_routes_serving_stop_excludes_inactive(self) -> None:
        stop = StopFactory(code="STP_INACT")
        route = RouteFactory(is_active=False)
        route.stops.add(stop)
        results = routes_serving_stop("STP_INACT", active_only=True)
        assert route not in results
