"""Definición del schedule de tareas periódicas de Celery Beat.

Beat es el equivalente distribuido de cron. Solo debe correr
una instancia (el servicio 'beat' en docker-compose.yml).

Este módulo define el schedule que se importa en base.py:
  CELERY_BEAT_SCHEDULE = from apps.tasks.beat_schedule import BEAT_SCHEDULE
"""

from __future__ import annotations

from celery.schedules import crontab

BEAT_SCHEDULE = {
    # Limpieza de posiciones antiguas: cada hora
    "cleanup-old-positions": {
        "task": "apps.tasks.workers.cleanup_old_positions",
        "schedule": crontab(minute=0),  # Al inicio de cada hora
        "kwargs": {"hours": 24},
    },
    # Resumen de flota: cada 30 segundos
    "broadcast-fleet-summary": {
        "task": "apps.tasks.workers.broadcast_fleet_summary",
        "schedule": 30.0,  # Cada 30 segundos
    },
}
