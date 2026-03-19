"""Definición de tareas Celery del laboratorio.

Las tareas se definen con @shared_task en lugar de @app.task para
evitar imports circulares: shared_task usa la app Celery activa
en tiempo de ejecución, no en tiempo de importación.

Flujo principal:
  ingest_vehicle_position → guarda en DB → publica en Channel Layer
  → VehicleTrackingConsumer lo recibe → lo reenvía al cliente WebSocket
"""

from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone

from asgiref.sync import async_to_sync
from celery import shared_task
from channels.layers import get_channel_layer
from django.contrib.gis.geos import Point
from django.utils import timezone as django_tz

from apps.tracking.models import VehiclePosition

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=5)
def ingest_vehicle_position(
    self,
    vehicle_id: str,
    lat: float,
    lon: float,
    speed_kmh: float,
    heading: float,
    timestamp: str,
) -> dict:
    """Ingesta una posición vehicular, la persiste y la publica en tiempo real.

    Esta tarea es el núcleo del pipeline de telemetría:
      1. Valida y persiste el registro en PostgreSQL/PostGIS.
      2. Publica la posición en el Channel Layer de Redis.
      3. Todos los WebSocket consumers suscritos al grupo del vehículo
         reciben la actualización de inmediato.

    Args:
        vehicle_id: Identificador del vehículo (ej: "bus-001").
        lat: Latitud en grados decimales.
        lon: Longitud en grados decimales.
        speed_kmh: Velocidad en km/h.
        heading: Dirección en grados (0–360).
        timestamp: ISO 8601 timestamp reportado por el vehículo.
    """
    try:
        ts = datetime.fromisoformat(timestamp).replace(tzinfo=timezone.utc)
        position = VehiclePosition.objects.create(
            vehicle_id=vehicle_id,
            location=Point(lon, lat, srid=4326),
            speed_kmh=speed_kmh,
            heading=heading,
            timestamp=ts,
        )
    except Exception as exc:
        logger.error("[ingest_vehicle_position] Error al persistir: %s", exc)
        raise self.retry(exc=exc)

    # Publicar en el Channel Layer para que los consumers WebSocket
    # puedan reenviar la posición a los clientes conectados.
    channel_layer = get_channel_layer()
    event = {
        # Mapea al método vehicle_position() del consumer
        "type": "vehicle.position",
        "vehicle_id": vehicle_id,
        "lat": lat,
        "lon": lon,
        "speed_kmh": speed_kmh,
        "heading": heading,
        "timestamp": timestamp,
    }

    # Publicar en el grupo del vehículo específico
    async_to_sync(channel_layer.group_send)(f"vehicle_{vehicle_id}", event)

    # Publicar también en el grupo de flota completa
    async_to_sync(channel_layer.group_send)("fleet", event)

    logger.info("[ingest_vehicle_position] %s ingresado (id=%s)", vehicle_id, position.id)
    return {"position_id": position.id, "vehicle_id": vehicle_id}


@shared_task
def cleanup_old_positions(hours: int = 24) -> dict:
    """Elimina posiciones vehiculares con más de `hours` horas de antigüedad.

    Tarea periódica programada en beat_schedule.py.
    Mantiene la tabla de posiciones en un tamaño manejable.
    """
    cutoff = django_tz.now() - timedelta(hours=hours)
    deleted, _ = VehiclePosition.objects.filter(created_at__lt=cutoff).delete()
    logger.info("[cleanup_old_positions] %d registros eliminados (cutoff: %s)",
                deleted, cutoff)
    return {"deleted": deleted, "cutoff": cutoff.isoformat()}


@shared_task
def broadcast_fleet_summary() -> dict:
    """Publica un resumen de la flota activa en el grupo 'fleet' de Redis.

    Tarea periódica que envía el conteo de vehículos activos a todos
    los clientes del FleetOverviewConsumer.
    """
    from django.db.models import Count

    summary = (
        VehiclePosition.objects.filter(
            timestamp__gte=django_tz.now() - timedelta(minutes=5)
        )
        .values("vehicle_id")
        .annotate(count=Count("id"))
    )

    active_vehicles = [row["vehicle_id"] for row in summary]

    channel_layer = get_channel_layer()
    async_to_sync(channel_layer.group_send)(
        "fleet",
        {
            "type": "vehicle.position",
            "event": "fleet_summary",
            "active_vehicles": active_vehicles,
            "active_count": len(active_vehicles),
        },
    )

    return {"active_count": len(active_vehicles)}
