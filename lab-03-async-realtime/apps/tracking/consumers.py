"""WebSocket consumers para seguimiento vehicular en tiempo real.

Flujo de datos:
  1. El cliente abre ws://host/ws/tracking/{vehicle_id}/
  2. El consumer se suscribe al grupo Redis "vehicle_{vehicle_id}"
  3. El worker Celery, al ingestar una posición nueva, hace group_send
     al mismo grupo
  4. El consumer recibe el mensaje del grupo y lo reenvía al cliente
"""

from __future__ import annotations

import json

from channels.generic.websocket import AsyncWebsocketConsumer


class VehicleTrackingConsumer(AsyncWebsocketConsumer):
    """Consumer que transmite posiciones de un vehículo en tiempo real."""

    async def connect(self) -> None:
        """Se ejecuta cuando el cliente abre la conexión WebSocket.

        Extrae el vehicle_id de la URL, construye el nombre del grupo
        en Redis y suscribe este consumer a ese grupo.
        """
        self.vehicle_id: str = self.scope["url_route"]["kwargs"]["vehicle_id"]
        self.group_name: str = f"vehicle_{self.vehicle_id}"

        # Suscribirse al grupo Redis para este vehículo
        await self.channel_layer.group_add(self.group_name, self.channel_name)
        await self.accept()

        await self.send(
            text_data=json.dumps(
                {
                    "type": "connection_established",
                    "vehicle_id": self.vehicle_id,
                    "message": f"Suscrito al seguimiento de {self.vehicle_id}.",
                }
            )
        )

    async def disconnect(self, code: int) -> None:
        """Se ejecuta al cerrar la conexión. Abandona el grupo Redis."""
        await self.channel_layer.group_discard(self.group_name,
                                               self.channel_name)

    async def receive(self, text_data: str) -> None:
        """Recibe mensajes del cliente WebSocket (ping/keepalive)."""
        try:
            data = json.loads(text_data)
        except json.JSONDecodeError:
            return

        if data.get("type") == "ping":
            await self.send(text_data=json.dumps({"type": "pong"}))

    # ── Handlers de mensajes del Channel Layer ───────────────────────────────
    # Estos métodos son llamados por el Channel Layer cuando otro proceso
    # (worker Celery) hace group_send con el tipo correspondiente.

    async def vehicle_position(self, event: dict) -> None:
        """Recibe una posición nueva del Channel Layer
        y la reenvía al cliente."""
        await self.send(
            text_data=json.dumps(
                {
                    "type": "vehicle.position",
                    "vehicle_id": event["vehicle_id"],
                    "lat": event["lat"],
                    "lon": event["lon"],
                    "speed_kmh": event["speed_kmh"],
                    "heading": event["heading"],
                    "timestamp": event["timestamp"],
                }
            )
        )


class FleetOverviewConsumer(AsyncWebsocketConsumer):
    """Consumer que transmite posiciones de toda la flota en tiempo real.

    A diferencia de VehicleTrackingConsumer (un vehículo específico),
    este consumer se suscribe al grupo "fleet" y recibe actualizaciones
    de todos los vehículos activos.
    """

    GROUP_NAME = "fleet"

    async def connect(self) -> None:
        await self.channel_layer.group_add(self.GROUP_NAME, self.channel_name)
        await self.accept()

    async def disconnect(self, code: int) -> None:
        await self.channel_layer.group_discard(self.GROUP_NAME,
                                               self.channel_name)

    async def receive(self, text_data: str) -> None:
        pass

    async def vehicle_position(self, event: dict) -> None:
        """Reenvía cualquier actualización de posición al cliente de flota."""
        await self.send(text_data=json.dumps(event))
