"""Tests de WebSocket consumers.

WebsocketCommunicator simula una conexión WebSocket completa en memoria,
sin necesidad de un servidor real ni de abrir puertos. Es la herramienta
estándar de Channels para testear consumers de forma aislada.
"""

from __future__ import annotations

import pytest
from channels.testing import WebsocketCommunicator

from config.asgi import application


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
class TestVehicleTrackingConsumer:
    """Tests del consumer de seguimiento de un vehículo específico."""

    async def test_connect_returns_connection_established(self):
        """Al conectarse, el consumer envía un mensaje de confirmación."""
        communicator = WebsocketCommunicator(
            application,
            "/ws/tracking/bus-001/",
            headers=[(b"origin", b"http://testserver")],
        )
        connected, _ = await communicator.connect()
        assert connected

        response = await communicator.receive_json_from()
        assert response["type"] == "connection_established"
        assert response["vehicle_id"] == "bus-001"
        assert "message" in response

        await communicator.disconnect()

    async def test_connect_with_different_vehicle_ids(self):
        """Cada vehicle_id genera un grupo Redis distinto."""
        comm_a = WebsocketCommunicator(
            application,
            "/ws/tracking/bus-001/",
            headers=[(b"origin", b"http://testserver")],
        )
        comm_b = WebsocketCommunicator(
            application,
            "/ws/tracking/bus-002/",
            headers=[(b"origin", b"http://testserver")],
        )

        connected_a, _ = await comm_a.connect()
        connected_b, _ = await comm_b.connect()
        assert connected_a
        assert connected_b

        resp_a = await comm_a.receive_json_from()
        resp_b = await comm_b.receive_json_from()

        assert resp_a["vehicle_id"] == "bus-001"
        assert resp_b["vehicle_id"] == "bus-002"

        await comm_a.disconnect()
        await comm_b.disconnect()

    async def test_ping_returns_pong(self):
        """El consumer responde pong a un ping del cliente."""
        communicator = WebsocketCommunicator(
            application,
            "/ws/tracking/bus-001/",
            headers=[(b"origin", b"http://testserver")],
        )
        await communicator.connect()
        await communicator.receive_json_from()  # connection_established

        await communicator.send_json_to({"type": "ping"})
        response = await communicator.receive_json_from()
        assert response["type"] == "pong"

        await communicator.disconnect()

    async def test_invalid_json_does_not_crash(self):
        """El consumer ignora payloads inválidos sin cerrarse."""
        communicator = WebsocketCommunicator(
            application,
            "/ws/tracking/bus-001/",
            headers=[(b"origin", b"http://testserver")],
        )
        await communicator.connect()
        await communicator.receive_json_from()  # connection_established

        await communicator.send_to(text_data="esto no es json")
        # No debe enviar nada ni cerrarse
        assert await communicator.receive_nothing()

        await communicator.disconnect()

    async def test_vehicle_position_event_forwarded_to_client(self):
        """Un evento vehicle.position del Channel
        Layer llega al cliente WebSocket."""
        from channels.layers import get_channel_layer

        communicator = WebsocketCommunicator(
            application,
            "/ws/tracking/bus-001/",
            headers=[(b"origin", b"http://testserver")],
        )
        await communicator.connect()
        await communicator.receive_json_from()  # connection_established

        channel_layer = get_channel_layer()
        await channel_layer.group_send(
            "vehicle_bus-001",
            {
                "type": "vehicle.position",
                "vehicle_id": "bus-001",
                "lat": 9.9347,
                "lon": -84.0875,
                "speed_kmh": 45.0,
                "heading": 270.0,
                "timestamp": "2026-03-18T22:00:00",
            },
        )

        response = await communicator.receive_json_from()
        assert response["type"] == "vehicle.position"
        assert response["vehicle_id"] == "bus-001"
        assert response["lat"] == 9.9347
        assert response["speed_kmh"] == 45.0

        await communicator.disconnect()


@pytest.mark.asyncio
@pytest.mark.django_db(transaction=True)
class TestFleetOverviewConsumer:
    """Tests del consumer de vista general de la flota."""

    async def test_connect_to_fleet(self):
        """El consumer de flota acepta conexiones sin vehicle_id."""
        communicator = WebsocketCommunicator(
            application,
            "/ws/fleet/",
            headers=[(b"origin", b"http://testserver")],
        )
        connected, _ = await communicator.connect()
        assert connected
        await communicator.disconnect()

    async def test_fleet_receives_any_vehicle_position(self):
        """El consumer de flota recibe posiciones de cualquier vehículo."""
        from channels.layers import get_channel_layer

        communicator = WebsocketCommunicator(
            application,
            "/ws/fleet/",
            headers=[(b"origin", b"http://testserver")],
        )
        await communicator.connect()

        channel_layer = get_channel_layer()
        await channel_layer.group_send(
            "fleet",
            {
                "type": "vehicle.position",
                "vehicle_id": "bus-099",
                "lat": 9.95,
                "lon": -84.10,
                "speed_kmh": 30.0,
                "heading": 90.0,
                "timestamp": "2026-03-18T22:00:00",
            },
        )

        response = await communicator.receive_json_from()
        assert response["vehicle_id"] == "bus-099"

        await communicator.disconnect()
