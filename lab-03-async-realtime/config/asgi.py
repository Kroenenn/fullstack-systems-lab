"""Punto de entrada ASGI — requerido por Django Channels.

El ProtocolTypeRouter examina cada conexión entrante y la dirige
según su protocolo:

  - "http"      → Django views estándar (igual que WSGI)
  - "websocket" → Channels consumers (conexiones persistentes)

AuthMiddlewareStack inyecta el usuario autenticado en el scope
del WebSocket, igual que SessionMiddleware lo hace en HTTP.
"""

from __future__ import annotations

import os

from channels.auth import AuthMiddlewareStack
from channels.routing import ProtocolTypeRouter, URLRouter
from channels.security.websocket import AllowedHostsOriginValidator
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

# Inicializar Django antes de importar consumers (necesitan el ORM)
django_asgi_app = get_asgi_application()

from apps.tracking.routing import websocket_urlpatterns  # noqa: E402

application = ProtocolTypeRouter(
    {
        "http": django_asgi_app,
        "websocket": AllowedHostsOriginValidator(
            AuthMiddlewareStack(
                URLRouter(websocket_urlpatterns)
            )
        ),
    }
)
