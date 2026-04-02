# Arquitectura — Lab 11: Rust Ingestor de Telemetría GPS

## Visión General

Lab 11 implementa un microservicio de ingestión de telemetría GPS escrito en Rust. Su responsabilidad es consumir mensajes de posición de vehículos publicados vía MQTT, validarlos semánticamente y almacenarlos en Redis como estado actual y stream histórico.

El servicio demuestra los conceptos clave de Rust en un contexto de producción real:
- **Ownership y borrowing**: `RedisSink` posee el `redis::Client`; las posiciones se pasan por referencia.
- **Tipos seguros**: `VehiclePosition` encapsula las reglas de dominio; `ValidationError` es un enum exhaustivo.
- **Concurrencia sin data races**: Tokio gestiona el event loop de rumqttc y las conexiones Redis de forma segura.
- **Manejo de errores explícito**: El operador `?` propaga errores; las posiciones inválidas se descartan con log, no con panic.

---

## Diagrama de Componentes

```
┌─────────────────────────────────────────────────────────────────┐
│                       STACK LAB 11                              │
│                                                                 │
│  ┌────────────────────────────────────────────────────────┐     │
│  │  publisher (Rust binary)                               │     │
│  │                                                        │     │
│  │  Bus { vehicle_id, route_id, lat, lon, speed, bearing }│     │
│  │  LCG → variación GPS simulada                          │     │
│  │  serde_json → JSON payload                             │     │
│  │  rumqttc → publica cada 1s                             │     │
│  └───────────────────────────┬────────────────────────────┘     │
│                              │ MQTT QoS1                        │
│              topic: transit/vehicles/{id}/position              │
│                              │                                  │
│  ┌───────────────────────────▼────────────────────────────┐     │
│  │  NanoMQ (broker MQTT)                                  │     │
│  │  Puerto 1883                                           │     │
│  └───────────────────────────┬────────────────────────────┘     │
│                              │ MQTT QoS1                        │
│              topic: transit/vehicles/+/position                 │
│                              │                                  │
│  ┌───────────────────────────▼────────────────────────────┐     │
│  │  ingestor (Rust binary)                                │     │
│  │                                                        │     │
│  │  rumqttc EventLoop.poll()                              │     │
│  │    └── Packet::Publish                                 │     │
│  │          └── serde_json::from_slice::<VehiclePosition> │     │
│  │                └── VehiclePosition.validate()          │     │
│  │                      ├── Ok  → RedisSink.publish()     │     │
│  │                      └── Err → warn! + descarte        │     │
│  └───────────────────────────┬────────────────────────────┘     │
│                              │ TCP (multiplexed)                │
│                              │                                  │
│  ┌───────────────────────────▼────────────────────────────┐     │
│  │  Redis 7                                               │     │
│  │  Puerto 6379                                           │     │
│  │                                                        │     │
│  │  SET transit:vehicle:{id}:latest <json> EX 300         │     │
│  │    → Última posición por vehículo, TTL 5 min           │     │
│  │                                                        │     │
│  │  XADD transit:positions MAXLEN ~ 1000 * ...            │     │
│  │    → Stream global de posiciones, cap ~1000 entradas   │     │
│  └────────────────────────────────────────────────────────┘     │
└─────────────────────────────────────────────────────────────────┘
```

---

## Estructura del Crate

```
rust-ingestor (package)
│
├── [lib]  src/lib.rs          — exporta los módulos públicos
│
├── [bin]  src/main.rs         — ingestor: EventLoop → validate → RedisSink
├── [bin]  src/bin/publisher.rs— simulador GPS: 3 buses, LCG, 1 pos/s
│
├── src/models.rs              — VehiclePosition + ValidationError
├── src/mqtt.rs                — create_client() + constantes de topic
└── src/redis_sink.rs          — RedisSink: SET latest + XADD stream
```

### Dependencias principales

| Crate | Propósito |
|---|---|
| `tokio` | Runtime async: gestiona el event loop MQTT y las conexiones Redis |
| `rumqttc` | Cliente MQTT puro Rust; gestiona reconexión automáticamente |
| `redis` (tokio-comp) | Cliente Redis async sobre Tokio; conexión multiplexada |
| `serde` + `serde_json` | Serialización/deserialización del payload JSON |
| `anyhow` | Propagación de errores en el binario (vs `thiserror` en libs) |
| `tracing` | Logging estructurado con campos clave-valor |
| `chrono` | Timestamp Unix en milisegundos para el publisher |

---

## Flujo de Datos

```
publisher
  └── LCG.step() → coordenadas GPS ±0.0005° (~55 m)
        └── VehiclePosition { vehicle_id, route_id, lat, lon, speed_kmh, bearing, ts }
              └── serde_json::to_string()
                    └── MQTT PUBLISH  transit/vehicles/{id}/position  QoS1

NanoMQ
  └── retiene mensajes hasta que el ingestor los consuma (QoS1)

ingestor
  └── rumqttc::EventLoop::poll()
        └── Event::Incoming(Packet::Publish)
              └── serde_json::from_slice::<VehiclePosition>()
                    ├── Err  → warn!(topic, error) — payload ignorado
                    └── Ok
                          └── VehiclePosition::validate()
                                ├── Err  → warn!(vehicle_id, error) — descartado
                                └── Ok
                                      └── RedisSink::publish()
                                            ├── SET transit:vehicle:{id}:latest <json> EX 300
                                            └── XADD transit:positions MAXLEN ~ 1000 * ...

Redis
  ├── transit:vehicle:bus-001:latest  → {"vehicle_id":"bus-001","lat":9.9281,...}
  ├── transit:vehicle:bus-002:latest  → {...}
  ├── transit:vehicle:bus-003:latest  → {...}
  └── transit:positions               → stream: 1703...-0 {"vehicle_id":"bus-001",...}
                                                 1703...-1 {"vehicle_id":"bus-002",...}
                                                 ...
```

---

## Reglas de Validación

| Campo | Regla | Error |
|---|---|---|
| `vehicle_id` | No vacío (trim) | `EmptyVehicleId` |
| `route_id` | No vacío (trim) | `EmptyRouteId` |
| `lat` | `[-90.0, 90.0]` | `InvalidLatitude` |
| `lon` | `[-180.0, 180.0]` | `InvalidLongitude` |
| `speed_kmh` | `[0.0, 200.0]` | `InvalidSpeed` |
| `bearing` | `[0.0, 360.0)` si presente | `InvalidBearing` |

Las posiciones inválidas se descartan con un `warn!` estructurado — nunca causan panic ni detienen el servicio.

---

## Almacenamiento Redis

### Última posición (`SET ... EX 300`)

```
KEY   transit:vehicle:bus-001:latest
VALUE {"vehicle_id":"bus-001","route_id":"R01","lat":9.9281,"lon":-84.0907,
       "speed_kmh":45.0,"bearing":270.0,"ts":1700000000000}
TTL   300 s  (se renueva en cada actualización)
```

Uso: consulta rápida del estado actual de un vehículo concreto. Si el vehículo deja de reportar, la clave expira automáticamente.

### Stream histórico (`XADD MAXLEN ~ 1000`)

```
KEY   transit:positions
TYPE  Redis Stream
CAP   ~ 1000 entradas (memoria acotada)

ENTRY 1703000000000-0
  vehicle_id  bus-001
  route_id    R01
  lat         9.928100
  lon         -84.090700
  speed_kmh   45.0
  ts          1703000000000
```

Uso: consulta de las últimas N posiciones de todos los vehículos, ordenadas por tiempo de inserción. Diseñado para alimentar el pipeline del Lab 04 (TimescaleDB via Prefect).

---

## Diseño del Ingestor — Reconexión MQTT

`rumqttc` gestiona la reconexión automáticamente: cuando `EventLoop::poll()` devuelve `Err`, el loop continúa esperando 5 segundos antes del siguiente intento. El broker NanoMQ retiene los mensajes QoS1 durante la desconexión (dentro del tiempo de persistencia del broker).

```rust
Err(e) => {
    error!(error = %e, "error en el event loop MQTT, reintentando en 5s");
    tokio::time::sleep(Duration::from_secs(5)).await;
    // rumqttc reintenta la conexión en el siguiente poll()
}
```

---

## Conexión con Otros Labs

| Lab | Relación |
|---|---|
| Lab 04 (Prefect + TimescaleDB) | El stream `transit:positions` puede ser consumido por un flow Prefect para cargar posiciones en TimescaleDB como serie temporal |
| Lab 08 (MQTT + NanoMQ) | Mismo broker NanoMQ; los topics `transit/vehicles/+/position` siguen la misma convención de Lab 08 |
| Lab 07 (Prometheus + Grafana) | El ingestor podría exponer métricas (`messages_ingested_total`, `validation_errors_total`) para scraping |

---

## Redes Docker

```
transit-net
  ├── nanomq      — broker MQTT (puerto 1883)
  ├── redis       — almacén (puerto 6379)
  ├── ingestor    — consume MQTT, escribe Redis
  └── publisher   — genera telemetría simulada
```

---

## Decisiones de Diseño

| Decisión | Alternativa | Motivo |
|---|---|---|
| `rumqttc` sobre `paho-mqtt` | paho-mqtt (C bindings) | rumqttc es puro Rust: seguro en memoria, sin dependencias de sistema, reconexión automática integrada |
| Conexión Redis multiplexada | Pool de conexiones | Para el throughput de este lab (≤ 10 msg/s) una sola conexión multiplexada es suficiente y más simple |
| `redis::cmd()` explícito | `AsyncCommands::xadd()` | Más robusto ante cambios de API entre versiones del crate; XADD MAXLEN no tiene wrapper estable en todas las versiones |
| LCG en publisher | Crate `rand` | Evita una dependencia extra para un uso tan acotado; el LCG es suficiente para variación visual |
| `VehiclePosition` compartida entre binarios | DTOs separados | Garantiza que el publisher emite exactamente el esquema que el ingestor espera; reutilización real del crate |
| `#[ignore]` en tests de integración | Siempre correr | Los tests unitarios corren sin Docker; los de integración se activan con `--ignored` cuando el stack está levantado |
