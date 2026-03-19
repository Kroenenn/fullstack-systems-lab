"""Configuración compartida de pytest para el Lab 03.

El override de CHANNEL_LAYERS reemplaza RedisChannelLayer por
InMemoryChannelLayer durante los tests. Esto garantiza:
  - Los tests no dependen de Redis externo
  - Cada test tiene una capa de mensajería aislada
  - group_send y los consumers se comunican en el mismo proceso

Nota crítica — AllowedHostsOriginValidator es una FUNCIÓN, no una clase:
  Al importarse config/asgi.py, la función lee settings.ALLOWED_HOSTS en ese
  instante y crea un OriginValidator(app, allowed_origins=[...]) con el valor
  capturado. Cualquier override posterior de settings.ALLOWED_HOSTS no tiene
  efecto porque allowed_origins ya está fijo en la instancia.

  La clase que ejecuta la validación es OriginValidator. Se parchea
  OriginValidator.__call__ a nivel de módulo (antes de que pytest importe
  los archivos de test) para que todos los WebsocketCommunicator puedan
  conectarse sin ser rechazados por el validador de origen.
"""

from __future__ import annotations

import pytest

# ── Patch de módulo sobre OriginValidator ────────────────────────────────────
# Se aplica antes de que pytest importe test_consumers.py (que importa
# config.asgi.application, creando la instancia de OriginValidator).
# Como Python resuelve __call__ desde la CLASE en tiempo de llamada,
# el patch afecta instancias existentes y futuras.
from channels.security.websocket import OriginValidator as _OriginValidator


async def _passthrough(self, scope, receive, send):  # noqa: RUF029
    """Omite la validación de origen — solo para tests."""
    await self.application(scope, receive, send)


_OriginValidator.__call__ = _passthrough
# ─────────────────────────────────────────────────────────────────────────────


@pytest.fixture(autouse=True)
def use_in_memory_channel_layer(settings):
    """Reemplaza RedisChannelLayer por InMemoryChannelLayer en todos los tests.

    También agrega 'testserver' a ALLOWED_HOSTS para que
    AllowedHostsOriginValidator acepte conexiones WebSocket desde
    WebsocketCommunicator, que envía Origin: http://testserver por defecto.
    """
    settings.CHANNEL_LAYERS = {
        "default": {
            "BACKEND": "channels.layers.InMemoryChannelLayer",
        }
    }
    settings.ALLOWED_HOSTS = ["testserver", "localhost", "127.0.0.1"]
