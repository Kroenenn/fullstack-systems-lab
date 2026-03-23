# Lab 03 — Async & Realtime: Django Channels · Celery · Redis · RabbitMQ · NanoMQ

## Descripción

Laboratorio de comunicación asíncrona y tiempo real. Se construye un sistema de seguimiento vehicular donde los vehículos publican su posición mediante el protocolo MQTT, un worker Celery ingesta y persiste los datos, y Django Channels los transmite en tiempo real por WebSocket a los clientes conectados.

Este laboratorio introduce el cambio de paradigma de WSGI (síncrono, una solicitud a la vez) a ASGI (asíncrono, múltiples conexiones concurrentes), que es el modelo que sustenta todas las funciones de tiempo real del stack SIMOVI: seguimiento vehicular en vivo, contadores de llegada, alertas de servicio y paneles de operador.

**Mini-proyecto:** pipeline de telemetría en tiempo real.

```
[Vehículo / Simulador MQTT]
        │  publica posición
        ▼
   [NanoMQ Broker]
        │  suscripción
        ▼
[Celery Worker — ingesta MQTT]
        │  persiste + publica en canal Redis
        ▼
   [Redis Channel Layer]
        │  fan-out
        ▼
[Django Channels — WebSocket Consumer]
        │  transmite en tiempo real
        ▼
[Clientes WebSocket — dashboard, pantallas]
```

---

## Tecnologías nuevas respecto al Lab 02

| Tecnología | Rol en el lab |
|---|---|
| Django Channels | Extensión ASGI de Django para WebSockets y conexiones de larga duración |
| Celery Worker | Procesamiento de tareas asíncronas fuera del ciclo HTTP request/response |
| Celery Beat | Scheduler de tareas periódicas: limpieza de datos, agregaciones, sincronización |
| Redis | Channel layer de Channels + broker de mensajes de Celery |
| RabbitMQ | Broker AMQP para comunicación confiable entre servicios internos |
| NanoMQ | Broker MQTT liviano optimizado para telemetría IoT de alta frecuencia |

---

## Conceptos clave

### WSGI vs ASGI

| | WSGI | ASGI |
|---|---|---|
| Modelo | Síncrono | Asíncrono |
| Concurrencia | Un request a la vez por proceso | Miles de conexiones concurrentes |
| Protocolos | HTTP | HTTP + WebSocket + MQTT bridge |
| Uso en SIMOVI | APIs REST (Labs 01-02) | Tiempo real, Channels (Lab 03+) |

### Channel Layer

Redis actúa como capa de mensajería entre los workers de Celery y los consumers de Channels. Cuando un worker ingesta una posición nueva, publica en un grupo de Redis. Todos los consumers WebSocket suscritos a ese grupo reciben el mensaje de forma inmediata.

### MQTT

Protocolo de mensajería publicación/suscripción diseñado para dispositivos IoT con ancho de banda limitado. Los vehículos publican en tópicos como `vehicles/{id}/position`. NanoMQ recibe y distribuye esos mensajes con latencia mínima.

---

## Estructura

```
lab-03-async-realtime/
├── docker-compose.yml              # 7 servicios: db, redis, rabbitmq, nanomq, web, worker, beat
├── Dockerfile                      # Imagen compartida: web + worker + beat
├── pyproject.toml
├── manage.py
├── .env                            # Variables de entorno de desarrollo
├── config/
│   ├── settings/
│   │   ├── base.py                 # Configuración compartida
│   │   └── local.py               # Configuración de desarrollo
│   ├── asgi.py                     # Punto de entrada ASGI — ProtocolTypeRouter
│   ├── urls.py                     # URLs HTTP raíz
│   └── wsgi.py                     # Compatibilidad WSGI
├── apps/
│   ├── tracking/                   # Seguimiento vehicular en tiempo real
│   │   ├── models.py               # VehiclePosition: posición, velocidad, timestamp
│   │   ├── consumers.py            # VehicleTrackingConsumer + FleetOverviewConsumer
│   │   ├── routing.py              # Enrutamiento WebSocket (equivalente a urls.py)
│   │   ├── serializers.py          # Serialización DRF de posiciones
│   │   ├── views.py                # Endpoints REST: historial, latest, history/{id}
│   │   └── urls.py                 # URLs REST de la app
│   └── tasks/                      # Celery
│       ├── celery.py               # Instancia Celery + autodiscover
│       ├── workers.py              # Tareas: ingest_vehicle_position, cleanup, summary
│       ├── beat_schedule.py        # Schedule periódico: limpieza cada hora, summary cada 30s
│       └── mqtt_ingester.py        # Proceso MQTT → Celery (suscribe a NanoMQ)
└── tests/
    ├── __init__.py
    ├── conftest.py             # InMemoryChannelLayer + patch de OriginValidator para tests
    ├── test_consumers.py       # 7 tests — VehicleTrackingConsumer y FleetOverviewConsumer
    └── test_tasks.py           # 8 tests — ingest_vehicle_position, cleanup, fleet summary
docs/
└── architecture.md             # Arquitectura, flujo de datos y decisiones de diseño
```

---

## Variables de entorno

```env
DJANGO_SETTINGS_MODULE=config.settings.local
SECRET_KEY=lab03-dev-secret-key
DEBUG=true
ALLOWED_HOSTS=localhost,127.0.0.1

POSTGRES_HOST=db
POSTGRES_PORT=5432
POSTGRES_DB=lab03
POSTGRES_USER=lab03_user
POSTGRES_PASSWORD=lab03_pass

REDIS_URL=redis://redis:6379/0

RABBITMQ_URL=amqp://guest:guest@rabbitmq:5672/

MQTT_HOST=nanomq
MQTT_PORT=1883
```

> `DJANGO_SETTINGS_MODULE` debe estar en el `.env` para que los servicios `worker` y `beat` encuentren la configuración de Django al arrancar.

---

## Ejecución

### 1. Levantar el entorno

```bash
docker compose up -d
```

Verificar que los 7 servicios estén activos:

```bash
docker compose ps
```

### 2. Aplicar migraciones

**Debe ejecutarse antes de que Beat funcione** — el scheduler `DatabaseScheduler` requiere las tablas de `django_celery_beat` en la base de datos.

```bash
docker compose exec web python manage.py migrate
docker compose restart beat
```

### 3. Verificar WebSocket

Desde el contenedor `web` (requiere el módulo `websockets` instalado en la imagen):

```bash
# Terminal 1 — escucha WebSocket
docker compose exec web python -c "
import asyncio, websockets, json

async def test():
    async with websockets.connect(
        'ws://localhost:8001/ws/tracking/bus-001/',
        additional_headers={'Origin': 'http://localhost'}
    ) as ws:
        print('Conectado:', json.loads(await ws.recv()))
        print('Posición:', json.loads(await ws.recv()))

asyncio.run(test())
"

# Terminal 2 — despacha una posición de prueba
docker compose exec worker python manage.py shell -c "
import apps.tasks.celery
from apps.tasks.workers import ingest_vehicle_position
r = ingest_vehicle_position.delay('bus-001', 9.9347, -84.0875, 45.0, 270.0, '2026-03-18T22:00:00')
print('Tarea:', r.id)
"
```

> El header `Origin: http://localhost` es requerido por `AllowedHostsOriginValidator`.
> Es necesario importar `apps.tasks.celery` antes de llamar `.delay()` en el shell para que la app Celery esté inicializada con el broker correcto.

### 4. Verificar ingesta de posiciones

```bash
docker compose exec web python manage.py shell -c "
from apps.tracking.models import VehiclePosition
print('Registros:', VehiclePosition.objects.count())
for p in VehiclePosition.objects.all(): print(p)
"
```

### 5. Simular ingesta MQTT

```bash
docker compose exec worker python -m apps.tasks.mqtt_ingester
```

### 6. Ejecutar los tests

```bash
docker compose exec web pytest tests/ -v
```

### 7. Detener el entorno

```bash
docker compose down
```

---

## Notas de implementación

- **NanoMQ no expone un endpoint de healthcheck estable** — el servicio arranca sin `condition: service_healthy`. El `mqtt_ingester` maneja la reconexión automáticamente.
- **Celery `autodiscover_tasks()` busca módulos llamados `tasks.py`** — como las tareas están en `workers.py`, se requiere `app.conf.include = ["apps.tasks.workers"]` en `celery.py`.
- **Beat requiere migraciones previas** — `DatabaseScheduler` persiste el schedule en la base de datos. Si Beat arranca antes de `migrate`, falla con `relation does not exist`.
- **`AllowedHostsOriginValidator` requiere el header `Origin`** — clientes WebSocket que no lo envíen automáticamente (como el módulo `websockets` de Python) deben pasarlo explícitamente.
- **`AllowedHostsOriginValidator` es una función de fábrica, no una clase** — lee `settings.ALLOWED_HOSTS` en el momento en que `asgi.py` se importa y crea un `OriginValidator` con esa lista congelada. En tests, parchear la función no tiene efecto; hay que parchear `OriginValidator.__call__` directamente.

---

## Qué demuestra este laboratorio

- Transición de WSGI a ASGI con Django Channels y Daphne
- `ProtocolTypeRouter` para enrutar HTTP y WebSocket en el mismo servidor
- Consumers WebSocket (`AsyncWebsocketConsumer`) para transmisión de datos en tiempo real
- Channel Layer sobre Redis para fan-out de mensajes entre workers y clientes WebSocket
- Celery Worker con `@shared_task` para procesamiento asíncrono desacoplado del ciclo HTTP
- Celery Beat con `DatabaseScheduler` para tareas periódicas gestionadas desde la base de datos
- Pipeline completo: tarea Celery → PostGIS → Channel Layer Redis → WebSocket → cliente
- Integración MQTT con NanoMQ para ingesta de telemetría IoT de vehículos
- RabbitMQ como broker AMQP confiable para Celery, separado del Channel Layer
