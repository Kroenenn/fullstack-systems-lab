"""Serializers DRF para la app tracking."""

from __future__ import annotations

from django.contrib.gis.geos import Point
from rest_framework import serializers

from .models import VehiclePosition


class VehiclePositionSerializer(serializers.ModelSerializer):
    lat = serializers.SerializerMethodField()
    lon = serializers.SerializerMethodField()

    class Meta:
        model = VehiclePosition
        fields = [
            "id",
            "vehicle_id",
            "lat",
            "lon",
            "speed_kmh",
            "heading",
            "timestamp",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def get_lat(self, obj: VehiclePosition) -> float:
        return obj.location.y

    def get_lon(self, obj: VehiclePosition) -> float:
        return obj.location.x


class VehiclePositionCreateSerializer(serializers.ModelSerializer):
    lat = serializers.FloatField(write_only=True)
    lon = serializers.FloatField(write_only=True)

    class Meta:
        model = VehiclePosition
        fields = ["vehicle_id", "lat",
                  "lon", "speed_kmh", "heading", "timestamp"]

    def validate_lat(self, value: float) -> float:
        if not (-90 <= value <= 90):
            raise serializers.ValidationError("La latitud debe "
                                              "estar entre -90 y 90.")
        return value

    def validate_lon(self, value: float) -> float:
        if not (-180 <= value <= 180):
            raise serializers.ValidationError("La longitud debe "
                                              "estar entre -180 y 180.")
        return value

    def create(self, validated_data: dict) -> VehiclePosition:
        lat = validated_data.pop("lat")
        lon = validated_data.pop("lon")
        validated_data["location"] = Point(lon, lat, srid=4326)
        return super().create(validated_data)
