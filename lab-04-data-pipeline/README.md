# Lab 04 — Data Pipeline: Prefect · TimescaleDB · Polars · GTFS

Pipeline ETL completo para datos de transporte público en formato GTFS.
Ingesta, transforma y almacena datos de paradas, rutas y eventos de vehículos
usando orquestación con Prefect y series temporales con TimescaleDB.


---

## Stack

| Tecnología      | Rol                                                         |
|-----------------|-------------------------------------------------------------|
| **Prefect 3**   | Orquestación de flows: dependencias, reintentos, UI         |
| **TimescaleDB** | PostgreSQL + hypertables para datos de series temporales    |
| **Polars**      | Transformaciones de DataFrames, lectura de GTFS y Parquet   |
| **GTFS**        | Formato estándar de datos de transporte público             |
| **Jupyter**     | Análisis exploratorio interactivo                           |

---

## Conceptos

### Prefect vs Celery
Celery es una cola de tareas **reactiva**: ejecuta una tarea cuando llega un mensaje.
Prefect es un **orquestador de workflows**: define grafos de tareas con dependencias,
reintentos con backoff, observabilidad centralizada y UI para monitorear runs.

```
Celery  → "cuando llegue un mensaje MQTT, procesar esta posición"
Prefect → "cada hora: descargar el feed GTFS → validar → transformar → cargar a la BD"
```

### TimescaleDB vs PostgreSQL
TimescaleDB **es** PostgreSQL: mismo driver (`psycopg2`), mismas queries SQL.
Agrega dos primitivos clave:

- **Hypertable**: tabla particionada automáticamente por tiempo. Una query
  `WHERE timestamp > NOW() - INTERVAL '1 hour'` solo toca la partición relevante.
- **`time_bucket()`**: agrupación por intervalos de tiempo, equivalente al
  `DATE_TRUNC` de SQL estándar pero más flexible.

```sql
-- Velocidad promedio por vehículo en ventanas de 5 minutos
SELECT time_bucket('5 minutes', recorded_at) AS bucket,
       vehicle_id,
       AVG(speed_kmh) AS avg_speed
FROM vehicle_events
WHERE recorded_at > NOW() - INTERVAL '1 hour'
GROUP BY bucket, vehicle_id
ORDER BY bucket;
```

### Polars vs Pandas
Polars usa Apache Arrow internamente. Sus ventajas en un pipeline ETL:

| Característica    | Polars                        | Pandas                  |
|-------------------|-------------------------------|-------------------------|
| Motor             | Rust + Apache Arrow           | NumPy / Python          |
| Evaluación        | Lazy (optimiza el plan)       | Eager (ejecuta al vuelo)|
| Lectura Parquet   | Cero copias                   | Copia en memoria        |
| Velocidad típica  | 5–20× más rápido              | Baseline                |

### GTFS (General Transit Feed Specification)
Formato estándar para datos de transporte público (Google Maps, OSM, SIMOVI).
Consiste en archivos `.txt` (CSV) con nombres fijos:

| Archivo          | Contenido                                        |
|------------------|--------------------------------------------------|
| `stops.txt`      | Paradas: id, nombre, latitud, longitud           |
| `routes.txt`     | Rutas: id, nombre corto, nombre largo, tipo      |
| `trips.txt`      | Viajes: ruta, servicio, destino                  |
| `stop_times.txt` | Horarios: llegada y salida por parada            |
| `calendar.txt`   | Calendario de servicios: días activos            |

---

## Estructura

```
lab-04-data-pipeline/
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── data/
│   └── sample_gtfs/              # Feed GTFS de ejemplo (buses San José, CR)
│       ├── stops.txt
│       ├── routes.txt
│       ├── trips.txt
│       ├── stop_times.txt
│       └── calendar.txt
├── models/
│   └── timescale_schema.sql      # DDL: tablas normales + hypertables
├── flows/
│   ├── ingest_gtfs.py            # Flow: GTFS → validar → cargar a TimescaleDB
│   ├── transform.py              # Flow: Polars → estadísticas → Parquet
│   └── analyze.py                # Flow: queries con time_bucket()
├── notebooks/
│   ├── explore_data.ipynb        # Análisis descriptivo: GTFS + series temporales
│   └── ml_demand.ipynb           # Predicción de demanda con rolling mean (Polars)
└── tests/
    ├── conftest.py               # Fixtures: schema, aislamiento de tablas
    └── test_flows.py             # 17 tests de integración (TimescaleDB real)
docs/
└── architecture.md               # Arquitectura, flujo de datos y decisiones de diseño
```

---

## Servicios Docker

| Servicio          | Puerto host | Descripción                               |
|-------------------|-------------|-------------------------------------------|
| `db`              | 5433        | TimescaleDB (pg 16) — 5433 evita colisión con otros labs |
| `prefect-server`  | 4200        | UI y API de Prefect                       |
| `prefect-worker`  | —           | Ejecuta los flows en un work pool         |
| `app`             | 8888        | Flows ad-hoc + JupyterLab                 |

---

## Inicio rápido

```bash
# 1. Levantar servicios
docker compose up -d

# 2. Correr el pipeline completo (el schema se aplica automáticamente en ingest)
docker compose exec app python flows/ingest_gtfs.py
docker compose exec app python flows/transform.py
docker compose exec app python flows/analyze.py

# 3. Tests
docker compose exec app pytest tests/ -v

# 4. UI de Prefect — ver runs, tasks y logs
# http://localhost:4200
```

---

## Notebooks de análisis

Los notebooks **no son parte del pipeline productivo** — son herramientas de
exploración interactiva que se usan después de que el pipeline ya cargó los datos.

| Notebook            | Contenido                                                     |
|---------------------|---------------------------------------------------------------|
| `explore_data.ipynb`| Resumen del feed GTFS, estadísticas por ruta, series temporales con `time_bucket()` |
| `ml_demand.ipynb`   | Feature engineering con Polars (lags, rolling mean), predicción baseline de abordajes |

Para abrirlos, lanzar JupyterLab desde el contenedor `app`:

```bash
docker compose exec app jupyter lab \
  --ip=0.0.0.0 --port=8888 --no-browser --allow-root \
  --notebook-dir=/app/notebooks
```

Luego abrir la URL con token que aparece en la consola (ej: `http://127.0.0.1:8888/lab?token=...`).

> **Nota**: ejecutar los tres flows antes de abrir los notebooks.
> Las celdas de series temporales (secciones 5–7 de `explore_data`) requieren
> datos en `vehicle_events` y `stop_ridership`, que genera `flows/analyze.py`.

---

## Hypertables creadas

| Tabla              | Tipo        | Columna de tiempo  | Descripción                        |
|--------------------|-------------|--------------------|------------------------------------|
| `stops`            | Normal      | —                  | Paradas del feed GTFS              |
| `routes`           | Normal      | —                  | Rutas del feed GTFS                |
| `trips`            | Normal      | —                  | Viajes del feed GTFS               |
| `vehicle_events`   | Hypertable  | `recorded_at`      | Posición + velocidad por vehículo  |
| `stop_ridership`   | Hypertable  | `recorded_at`      | Pasajeros por parada por intervalo |

---

## Qué demuestra este laboratorio

- **Orquestación de pipelines** con Prefect 3: flows, tasks, reintentos automáticos y UI de observabilidad
- **Series temporales** con TimescaleDB: creación de hypertables, particionado automático por tiempo y uso de `time_bucket()` para agregaciones eficientes
- **Transformaciones de alto rendimiento** con Polars: lectura de archivos GTFS (CSV), limpieza, joins y exportación a Parquet
- **Modelado de datos de transporte**: ingesta de un feed GTFS completo (paradas, rutas, viajes, horarios) en una base de datos relacional
- **Pipeline ETL reproducible**: cada etapa (ingest → transform → analyze) es un flow independiente que puede ejecutarse y monitorearse por separado