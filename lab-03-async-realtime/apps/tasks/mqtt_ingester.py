"""Puente MQTT → Celery.

Este módulo suscribe al broker NanoMQ y despacha una tarea Celery
por cada mensaje de telemetría recibido.

No es una tarea Celery — es un proceso largo que se ejecuta dentro
del worker con:
  docker compose exec worker python -m apps.tasks.mqtt_ingester

Tópicos MQTT esperados:
  vehicles/{vehicle_id}/position
  Payload JSON: {"lat": 9.93, "lon": -84.08, "speed_kmh": 45.2,
                 "heading": 270.0, "timestamp": "2024-01-01T12:00:00"}
"""

from __future__ import annotations

import json
import logging
import os
import signal
import sys

import django
import paho.mqtt.client as mqtt

logger = logging.getLogger(__name__)

MQTT_HOST = os.environ.get("MQTT_HOST", "nanomq")
MQTT_PORT = int(os.environ.get("MQTT_PORT", "1883"))
TOPIC_PATTERN = "vehicles/+/position"


def on_connect(client: mqtt.Client, userdata, flags, rc: int) -> None:
    if rc == 0:
        logger.info("[MQTT] Conectado a %s:%d", MQTT_HOST, MQTT_PORT)
        client.subscribe(TOPIC_PATTERN)
        logger.info("[MQTT] Suscrito a: %s", TOPIC_PATTERN)
    else:
        logger.error("[MQTT] Fallo de conexión (rc=%d)", rc)


def on_message(client: mqtt.Client, userdata, msg: mqtt.MQTTMessage) -> None:
    """Callback ejecutado por cada mensaje MQTT recibido.

    Extrae el vehicle_id del tópico, parsea el payload JSON
    y despacha la tarea de ingesta a Celery.
    """
    try:
        # Tópico: vehicles/{vehicle_id}/position
        parts = msg.topic.split("/")
        vehicle_id = parts[1]

        payload = json.loads(msg.payload.decode("utf-8"))

        # Importar acá para asegurar que Django está inicializado
        from apps.tasks.workers import ingest_vehicle_position

        ingest_vehicle_position.delay(
            vehicle_id=vehicle_id,
            lat=float(payload["lat"]),
            lon=float(payload["lon"]),
            speed_kmh=float(payload.get("speed_kmh", 0.0)),
            heading=float(payload.get("heading", 0.0)),
            timestamp=payload["timestamp"],
        )

        logger.info("[MQTT] Tarea despachada para %s", vehicle_id)

    except (KeyError, ValueError, json.JSONDecodeError) as exc:
        logger.warning("[MQTT] Payload inválido en %s: %s", msg.topic, exc)


def on_disconnect(client: mqtt.Client, userdata, rc: int) -> None:
    if rc != 0:
        logger.warning("[MQTT] Desconexión inesperada (rc=%d). Reconectando...", rc)


def run() -> None:
    """Inicia el cliente MQTT y mantiene el loop activo."""
    client = mqtt.Client(client_id="lab03-ingester", clean_session=True)
    client.on_connect = on_connect
    client.on_message = on_message
    client.on_disconnect = on_disconnect

    def shutdown(signum, frame) -> None:
        logger.info("[MQTT] Señal de cierre recibida. Desconectando...")
        client.disconnect()
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    client.connect(MQTT_HOST, MQTT_PORT, keepalive=60)
    logger.info("[MQTT] Iniciando loop de ingesta...")
    client.loop_forever()


if __name__ == "__main__":
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")
    django.setup()
    logging.basicConfig(level=logging.INFO)
    run()
