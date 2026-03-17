"""Serializers DRF para los modelos Stop y Route."""

from __future__ import annotations

from django.contrib.gis.geos import Point
from rest_framework import serializers

from .models import Route, Stop


class PointField(serializers.Field):
    """
    Campo personalizado para geometrías Point de GeoDjango.

    Acepta {"lat": float, "lon": float} en entrada y retorna
    {"lat": float, "lon": float} en salida. Convierte internamente
    al tipo Point de GEOS que usa PostGIS.
    """

    def to_representation(self, value: Point) -> dict[str, float]:
        return {"lat": value.y, "lon": value.x}

    def to_internal_value(self, data: dict) -> Point:
        if not isinstance(data, dict):
            raise serializers.ValidationError("Se esperaba un "
                                              "objeto con 'lat' y 'lon'.")
        try:
            lat = float(data["lat"])
            lon = float(data["lon"])
        except (KeyError, TypeError, ValueError) as exc:
            raise serializers.ValidationError(
                "Se requieren los campos 'lat' y 'lon' como valores numéricos."
            ) from exc
        if not (-90 <= lat <= 90):
            raise serializers.ValidationError("'lat' debe estar "
                                              "entre -90 y 90.")
        if not (-180 <= lon <= 180):
            raise serializers.ValidationError("'lon' debe estar "
                                              "entre -180 y 180.")
        return Point(lon, lat, srid=4326)


class StopSerializer(serializers.ModelSerializer):
    location = PointField()

    class Meta:
        model = Stop
        fields = [
            "id",
            "code",
            "name",
            "location",
            "zone",
            "total_routes",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]


class StopNearbySerializer(StopSerializer):
    """Extiende StopSerializer con la distancia calculada en metros."""

    distance_m = serializers.SerializerMethodField()

    class Meta(StopSerializer.Meta):
        fields = StopSerializer.Meta.fields + ["distance_m"]

    def get_distance_m(self, obj: Stop) -> float | None:
        distance = getattr(obj, "distance", None)
        if distance is not None:
            return round(distance.m, 1)
        return None


class RouteSerializer(serializers.ModelSerializer):
    stops = StopSerializer(many=True, read_only=True)
    stop_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Stop.objects.all(),
        write_only=True,
        source="stops",
    )

    class Meta:
        model = Route
        fields = [
            "id",
            "code",
            "name",
            "origin",
            "destination",
            "stops",
            "stop_ids",
            "is_active",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_at", "updated_at"]
