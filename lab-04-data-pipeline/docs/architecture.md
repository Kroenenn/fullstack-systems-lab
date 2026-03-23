# Lab 04 — Arquitectura y Funcionamiento

Este documento explica el pipeline ETL, el modelo de series temporales en TimescaleDB y los notebooks de análisis.

---

## Visión General

```
┌────────────────────────────────────────────────────────────────────┐
│                          Docker Network                            │
│                                                                    │
│  data/sample_gtfs/*.txt                                            │
│         │                                                          │
│         ▼ Prefect Flow                                             │
│  ┌──────────────────┐   Polars    ┌──────────────────────────────┐ │
│  │  ingest_gtfs.py  │ ──────────▶ │         TimescaleDB         │ │
│  │  (ETL: stops,    │             │  stops, routes, trips,       │ │
│  │   routes, trips) │             │  stop_times, calendar        │ │
│  └──────────────────┘             │                              │ │
│                                   │  vehicle_events (hypertable) │ │
│  ┌──────────────────┐   Polars    │  stop_ridership  (hypertable)│ │
│  │  transform.py    │ ──────────▶ │                             │ │
│  │  (estadísticas,  │             └──────────────────────────────┘ │
│  │   Parquet export)│                          │                   │
│  └──────────────────┘                          │ SQL time-series   │
│                                                ▼                   │
│  ┌──────────────────┐                 ┌──────────────┐             │
│  │   analyze.py     │ ────────────▶   │  Notebooks   │            │
│  │  (seed events,   │   Polars DF     │  (Jupyter)   │             │
│  │   fleet summary) │                 └──────────────┘             │
│  └──────────────────┘                                              │
└────────────────────────────────────────────────────────────────────┘

Prefect Server (puerto 4200) — orquesta y monitorea los flows
```

---

## Componentes

### Prefect — Orquestador de Flows

Prefect 3 usa `@flow` y `@task` para definir pipelines con dependencias, reintentos y observabilidad. Cada `@task` es una unidad de trabajo que Prefect puede:
- Reintentar ante fallos (`retries=3`)
- Cachear resultados
- Registrar duración y estado en la UI (puerto 4200)

En los tests se configura `PREFECT_API_URL=""` para correr flows localmente sin servidor.

### Polars — Transformaciones ETL

Los archivos GTFS son CSV con tipos heterogéneos. Polars los lee con `infer_schema_length=0` (todo como strings) para evitar inferencias incorrectas, luego castea explícitamente cada columna.

Las transformaciones incluyen:
- Filtrado de filas inválidas
- Extracción de hora desde strings `"HH:MM:SS"` (para clasificar períodos del día)
- Joins sin índices explícitos (Polars usa hash joins automáticamente)

### TimescaleDB — Series Temporales

TimescaleDB extiende PostgreSQL con **hypertables**: tablas que se particionan automáticamente por tiempo. Las dos hypertables del lab son:

| Hypertable | Chunk interval | Uso |
|---|---|---|
| `vehicle_events` | 1 día | Posiciones GPS de vehículos en tiempo real |
| `stop_ridership` | 1 día | Abordajes/descensos por parada cada 15 min |

La función `time_bucket('5 minutes', recorded_at)` agrega eventos en ventanas de 5 minutos — equivalente a `GROUP BY` sobre intervalos de tiempo, pero optimizada con índices de partición.

### GTFS — Formato de Datos

GTFS (General Transit Feed Specification) es el estándar de facto para datos de transporte público. Son archivos CSV con nombres fijos:

```
stops.txt       → paradas (id, nombre, lat, lon)
routes.txt      → rutas (id, nombre, agencia)
trips.txt       → viajes (id, ruta, servicio, horario)
stop_times.txt  → horarios por parada
calendar.txt    → calendarios de servicio (días hábiles, fines de semana)
```

---

## Flujo de Datos

```
GTFS (.txt)
    │
    ▼ read_gtfs_file (Polars)
    │
    ▼ validate_file (conteo, columnas requeridas)
    │
    ▼ load_stops / load_routes / ... (psycopg2 execute_values)
    │ ON CONFLICT DO UPDATE (idempotente)
    ▼
TimescaleDB (tablas relacionales)
    │
    ▼ fetch_table (Polars DataFrame)
    │
    ▼ compute_route_stats / compute_busiest_stops / ...
    │
    ▼ export_parquet → data/processed/
```

---

## Notebooks

### `explore_data.ipynb`

Análisis exploratorio interactivo. Se ejecuta dentro del contenedor `app` con JupyterLab:

```bash
docker compose exec app jupyter lab --ip=0.0.0.0 --port=8888 --no-browser
```

Conecta a TimescaleDB con psycopg2, ejecuta queries con `time_bucket()`, y visualiza con Matplotlib.

### `ml_demand.ipynb`

Modelo predictivo de demanda con scikit-learn:
1. Feature engineering con Polars: lag features (`shift(1).over('stop_id')`)
2. Rolling mean como baseline
3. Regresión lineal para predicción del próximo bucket de 15 min
4. Evaluación con MAE por parada

---

## Decisiones de Diseño

| Decisión | Alternativa | Razón |
|---|---|---|
| Prefect sobre Celery | Celery Beat | Prefect está diseñado para pipelines con DAGs, reintentos y observabilidad; Celery es para tareas reactivas |
| TimescaleDB sobre InfluxDB | InfluxDB, ClickHouse | TimescaleDB es PostgreSQL — mismo driver (psycopg2), SQL estándar, joins con tablas relacionales |
| Polars sobre Pandas | Pandas, DuckDB | Lazy evaluation, zero-copy Parquet, API más ergonómica para ETL |
| execute_values con ON CONFLICT | ORM de Django | Bulk insert nativo de psycopg2 es significativamente más rápido; idempotencia garantizada |
| Puerto 5433 (no 5432) | Puerto estándar | Evita colisión con PostgreSQL de Labs 01/02 si corren simultáneamente |
| Chunk interval 1 día | 1 semana / 1 hora | Balance entre número de chunks (overhead) y tamaño de cada partición para datos de transporte |
