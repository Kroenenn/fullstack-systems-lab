"""Tests de tareas Celery.

Se usa CELERY_TASK_ALWAYS_EAGER = True para ejecutar las tareas
de forma síncrona en el mismo proceso, sin necesidad de un worker
real ni de RabbitMQ. El Channel Layer se mockea para aislar los
tests del Redis externo.
"""

from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from django.contrib.gis.geos import Point
from django.utils import timezone

from apps.tracking.models import VehiclePosition


@pytest.fixture(autouse=True)
def celery_eager(settings):
    """Ejecuta todas las tareas Celery de forma síncrona en tests."""
    settings.CELERY_TASK_ALWAYS_EAGER = True
    settings.CELERY_TASK_EAGER_PROPAGATES = True


@pytest.fixture
def mock_channel_layer():
    """Reemplaza el Channel Layer con un mock para aislar tests de Redis."""
    mock = MagicMock()
    mock.group_send = AsyncMock()
    with patch("apps.tasks.workers.get_channel_layer", return_value=mock):
        yield mock


@pytest.mark.django_db
class TestIngestVehiclePosition:
    """Tests de la tarea principal de ingesta de telemetría."""

    def test_creates_vehicle_position_record(self, mock_channel_layer):
        """La tarea persiste correctamente una posición en la base de datos."""
        from apps.tasks.workers import ingest_vehicle_position

        result = ingest_vehicle_position(
            vehicle_id="bus-001",
            lat=9.9347,
            lon=-84.0875,
            speed_kmh=45.0,
            heading=270.0,
            timestamp="2026-03-18T22:00:00",
        )

        assert VehiclePosition.objects.count() == 1
        position = VehiclePosition.objects.first()
        assert position.vehicle_id == "bus-001"
        assert abs(position.location.y - 9.9347) < 0.0001
        assert abs(position.location.x - (-84.0875)) < 0.0001
        assert position.speed_kmh == 45.0
        assert position.heading == 270.0
        assert result["vehicle_id"] == "bus-001"
        assert result["position_id"] == position.id

    def test_publishes_to_vehicle_group(self, mock_channel_layer):
        """La tarea publica la posición en el grupo Redis del vehículo."""
        from apps.tasks.workers import ingest_vehicle_position

        ingest_vehicle_position(
            vehicle_id="bus-002",
            lat=9.95,
            lon=-84.10,
            speed_kmh=30.0,
            heading=90.0,
            timestamp="2026-03-18T22:00:00",
        )

        # Debe publicar en el grupo específico del vehículo y en fleet
        calls = mock_channel_layer.group_send.call_args_list
        group_names = [call.args[0] for call in calls]
        assert "vehicle_bus-002" in group_names
        assert "fleet" in group_names

    def test_publishes_correct_event_type(self, mock_channel_layer):
        """El evento publicado tiene el tipo correcto para el consumer."""
        from apps.tasks.workers import ingest_vehicle_position

        ingest_vehicle_position(
            vehicle_id="bus-003",
            lat=9.93,
            lon=-84.08,
            speed_kmh=0.0,
            heading=0.0,
            timestamp="2026-03-18T22:00:00",
        )

        call = mock_channel_layer.group_send.call_args_list[0]
        event = call.args[1]
        # El tipo "vehicle.position" mapea al método vehicle_position() del consumer
        assert event["type"] == "vehicle.position"
        assert event["vehicle_id"] == "bus-003"

    def test_multiple_positions_same_vehicle(self, mock_channel_layer):
        """Se pueden ingestar múltiples posiciones del mismo vehículo."""
        from apps.tasks.workers import ingest_vehicle_position

        timestamps = [
            "2026-03-18T22:00:00",
            "2026-03-18T22:00:05",
            "2026-03-18T22:00:10",
        ]
        for ts in timestamps:
            ingest_vehicle_position(
                vehicle_id="bus-001",
                lat=9.9347,
                lon=-84.0875,
                speed_kmh=40.0,
                heading=270.0,
                timestamp=ts,
            )

        assert VehiclePosition.objects.filter(
            vehicle_id="bus-001").count() == 3


@pytest.mark.django_db
class TestCleanupOldPositions:
    """Tests de la tarea de limpieza de registros antiguos."""

    def test_deletes_records_older_than_threshold(self, mock_channel_layer):
        """Elimina posiciones con más de N horas de antigüedad."""
        from apps.tasks.workers import cleanup_old_positions

        # Crear posición antigua (25 horas atrás)
        old_position = VehiclePosition.objects.create(
            vehicle_id="bus-old",
            location=Point(-84.0875, 9.9347, srid=4326),
            speed_kmh=0.0,
            heading=0.0,
            timestamp=timezone.now() - timedelta(hours=25),
        )
        old_position.created_at = timezone.now() - timedelta(hours=25)
        VehiclePosition.objects.filter(pk=old_position.pk).update(
            created_at=timezone.now() - timedelta(hours=25)
        )

        # Crear posición reciente
        VehiclePosition.objects.create(
            vehicle_id="bus-new",
            location=Point(-84.0875, 9.9347, srid=4326),
            speed_kmh=0.0,
            heading=0.0,
            timestamp=timezone.now(),
        )

        result = cleanup_old_positions(hours=24)

        assert result["deleted"] == 1
        assert VehiclePosition.objects.filter(
            vehicle_id="bus-old").count() == 0
        assert VehiclePosition.objects.filter(
            vehicle_id="bus-new").count() == 1

    def test_returns_deleted_count(self, mock_channel_layer):
        """El resultado incluye el número de registros eliminados."""
        from apps.tasks.workers import cleanup_old_positions

        result = cleanup_old_positions(hours=24)

        assert "deleted" in result
        assert "cutoff" in result
        assert result["deleted"] == 0


@pytest.mark.django_db
class TestBroadcastFleetSummary:
    """Tests de la tarea de resumen de flota."""

    def test_publishes_summary_to_fleet_group(self, mock_channel_layer):
        """Publica un resumen al grupo 'fleet' del Channel Layer."""
        from apps.tasks.workers import broadcast_fleet_summary

        VehiclePosition.objects.create(
            vehicle_id="bus-001",
            location=Point(-84.0875, 9.9347, srid=4326),
            speed_kmh=40.0,
            heading=270.0,
            timestamp=timezone.now(),
        )

        result = broadcast_fleet_summary()

        assert result["active_count"] == 1
        mock_channel_layer.group_send.assert_called_once()
        call_args = mock_channel_layer.group_send.call_args
        assert call_args.args[0] == "fleet"

    def test_excludes_inactive_vehicles(self, mock_channel_layer):
        """No cuenta vehículos sin actividad reciente (más de 5 minutos)."""
        from apps.tasks.workers import broadcast_fleet_summary

        # Posición de hace 10 minutos — fuera del umbral de 5 minutos
        old = VehiclePosition.objects.create(
            vehicle_id="bus-inactive",
            location=Point(-84.0875, 9.9347, srid=4326),
            speed_kmh=0.0,
            heading=0.0,
            timestamp=timezone.now() - timedelta(minutes=10),
        )
        VehiclePosition.objects.filter(pk=old.pk).update(
            timestamp=timezone.now() - timedelta(minutes=10)
        )

        result = broadcast_fleet_summary()

        assert result["active_count"] == 0
