# Lab 03 — Arquitectura y Funcionamiento

Este documento explica el flujo de mensajes desde la ingesta MQTT hasta la entrega por WebSocket al cliente.

---

## Visión General

```
┌──────────────────────────────────────────────────────────────────────┐
│                           Docker Network                             │
│                                                                      │
│  Sensor GPS                                                          │
│  (publisher)                                                         │
│      │ MQTT publish                                                  │
│      ▼                                                               │
│  ┌──────────┐    consume     ┌──────────────┐   .delay()   ┌───────┐ │
│  │  NanoMQ  │ ────────────▶ │mqtt_ingester │ ───────────▶ │Celery │ │
│  │  (MQTT)  │                │  (thread)    │              │Worker │ │
│  └──────────┘                └──────────────┘              └───┬───┘ │
│                                                                │     │
│                                                      persist + │     │
│                                                      group_send│     │
│                                                                ▼     │
│  ┌──────────┐   channel     ┌──────────────┐   WS message  ┌──────┐  │
│  │  Redis   │ ◀──────────▶ │   Channels   │ ────────────▶│      │  │
│  │ (layer)  │               │  (Daphne)    │               │Client│  │
│  └──────────┘               └──────────────┘               └──────┘  │
│                                                                      │
│  ┌──────────┐   broker                                               │
│  │ RabbitMQ │ ◀──────────── Celery tasks                             │
│  └──────────┘                                                        │
│                                                                      │
│  ┌──────────┐   persist                                              │
│  │PostgreSQL│ ◀──────────── Celery worker                            │
│  └──────────┘                                                        │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Flujo de Datos Completo

1. **Sensor GPS** publica en `transit/vehicle/BUS-001/position` (NanoMQ)
2. **`mqtt_ingester`** (hilo del worker) consume el mensaje y llama `ingest_vehicle_position.delay(...)` — despacha la tarea a Celery sin bloquear
3. **Celery Worker** ejecuta la tarea:
   - Persiste `VehiclePosition` en PostgreSQL (con geometría PostGIS)
   - Llama `channel_layer.group_send("vehicle_BUS-001", event)` dos veces: una al grupo del vehículo, otra al grupo `"fleet"`
4. **Redis** (Channel Layer) enruta el evento a los consumers suscritos
5. **`VehicleTrackingConsumer`** (o `FleetOverviewConsumer`) recibe el evento y hace `self.send(text_data=json.dumps(event))` al WebSocket conectado

---

## Componentes

### NanoMQ — Broker MQTT

Broker MQTT liviano para telemetría IoT. Cada vehículo publica en su propio topic:
```
transit/vehicle/BUS-001/position
transit/vehicle/BUS-002/position
```

### mqtt_ingester — Consumidor MQTT

Hilo dentro del worker de Celery que se mantiene suscrito al wildcard `transit/vehicle/+/position`. Al recibir un mensaje, no lo procesa directamente — lo despacha como tarea Celery para no bloquear el loop de MQTT.

### Celery + RabbitMQ — Procesamiento Asíncrono

**RabbitMQ** es el broker de mensajes: recibe tareas de productores y las entrega a workers. **Celery** es el framework de workers que ejecuta las tareas. La separación permite escalar workers horizontalmente sin cambiar el código.

La tarea `ingest_vehicle_position` tiene:
- `bind=True`: acceso a `self` para reintentos
- `max_retries=3`: reintenta ante fallos transitorios (ej. DB no disponible)
- `default_retry_delay=5`: espera 5s entre reintentos

### Django Channels + Daphne — WebSockets

Django es WSGI (síncrono). **Channels** añade soporte ASGI (asíncrono) para WebSockets. **Daphne** es el servidor ASGI que maneja conexiones WS persistentes.

Hay dos consumers:
- `VehicleTrackingConsumer`: suscrito al grupo `vehicle_{vehicle_id}` — solo recibe eventos de un vehículo
- `FleetOverviewConsumer`: suscrito al grupo `fleet` — recibe eventos de toda la flota

### Redis — Channel Layer

Redis actúa como bus de mensajes entre el worker de Celery (que llama `group_send`) y los consumers de Channels (que reciben `vehicle_position`). Sin Redis, los workers y los consumers no podrían comunicarse porque corren en procesos separados.

---

## WebSocket URLs

```
ws://localhost:8001/ws/tracking/BUS-001/   ← vehículo específico
ws://localhost:8001/ws/fleet/              ← toda la flota
```

---

## Decisiones de Diseño

| Decisión | Alternativa | Razón |
|---|---|---|
| MQTT → Celery (dispatch) | Procesamiento directo en hilo MQTT | Desacopla ingesta de procesamiento; Celery maneja reintentos y backpressure |
| RabbitMQ como broker Celery | Redis como broker | RabbitMQ tiene routing más avanzado (exchanges, routing keys); Redis es solo una lista |
| Redis como Channel Layer | InMemoryChannelLayer | InMemoryChannelLayer no persiste entre procesos; Redis permite múltiples workers |
| Daphne como servidor ASGI | uvicorn | Daphne es el servidor oficial de Django Channels; soporte nativo para el protocolo ASGI de Channels |
| Dos grupos (vehicle + fleet) | Solo un grupo fleet | Permite subscripción selectiva: un cliente puede seguir un vehículo sin recibir ruido de toda la flota |
