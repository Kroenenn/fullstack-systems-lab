# Lab 01 — Arquitectura y Funcionamiento

Este documento explica la estructura del lab, el flujo de datos entre scripts y las decisiones de diseño.

---

## Visión General

```
┌─────────────────────────────────────────────────────────────┐
│                      Docker Network                         │
│                                                             │
│   ┌─────────────────┐    psycopg2     ┌─────────────────┐   │
│   │ crud_postgres.py│ ──────────────▶ │   PostgreSQL    │   │
│   │                 │ ◀────────────── │   (lab01_db)    │   │
│   └─────────────────┘   SQL results   └─────────────────┘   │
│                                                             │
│   ┌─────────────────┐                                       │
│   │  io_formats.py  │  CSV → Polars → Parquet               │
│   │                 │  (sin DB, solo archivos locales)      │
│   └─────────────────┘                                       │
│                                                             │
│   ┌─────────────────┐                                       │
│   │  async_demo.py  │  asyncio + aiohttp (I/O concurrente)  │
│   └─────────────────┘                                       │
│                                                             │
│   ┌─────────────────┐                                       │
│   │tui_dashboard.py │  Textual TUI → consulta PostgreSQL    │
│   └─────────────────┘                                       │
└─────────────────────────────────────────────────────────────┘
```

---

## Scripts

### `crud_postgres.py`

Demuestra conexión directa a PostgreSQL con `psycopg2` sin ORM. Realiza:
- `CREATE TABLE` con schema de paradas de bus
- `INSERT` masivo con `execute_values` (bulk insert eficiente)
- `SELECT` con filtros y ordenamiento
- `UPDATE` y `DELETE` con confirmación de filas afectadas

La conexión se gestiona con context managers (`with psycopg2.connect(...) as conn`) para garantizar el cierre y rollback automático ante excepciones.

### `io_formats.py`

Pipeline de transformación de datos sin base de datos:

```
data/stops_raw.csv
       │
       ▼ leer con Polars (lazy frame)
       │
       ▼ transformar: filtrar, renombrar columnas, cast de tipos
       │
       ▼ escribir Parquet (columnar, comprimido)
data/stops_clean.parquet
```

**Por qué Polars sobre Pandas:** Polars usa Apache Arrow internamente, lo que permite lazy evaluation (el plan de query se optimiza antes de ejecutar) y operaciones vectorizadas en Rust. Para ETL de archivos es 5-20× más rápido que Pandas.

**Por qué Parquet sobre CSV:** Parquet es columnar y comprimido. Una query que solo necesita 2 de 10 columnas solo lee esas 2 columnas del disco. CSV siempre lee todo el archivo.

### `async_demo.py`

Demuestra concurrencia I/O con `asyncio`. Lanza múltiples peticiones HTTP en paralelo con `aiohttp` usando `asyncio.gather()`. Compara tiempos vs. requests síncronos para evidenciar la diferencia en workloads I/O-bound.

### `tui_dashboard.py`

Dashboard interactivo en terminal construido con **Textual**. Consulta las paradas de PostgreSQL y las muestra en una tabla navegable con teclado. Demuestra que las herramientas de inspección de datos no requieren un navegador web.

---

## Flujo de Datos

```
stops_raw.csv ──▶ io_formats.py ──▶ stops_clean.parquet
                                          │
                                          ▼ (datos de ejemplo)
                                   crud_postgres.py ──▶ PostgreSQL
                                                              │
                                                              ▼
                                                    tui_dashboard.py
```

---

## Testing

Los tests en `tests/test_scripts.py` usan pytest con fixtures que:
1. Crean una conexión a PostgreSQL de test
2. Aplican el schema
3. Insertan datos de prueba
4. Verifican los resultados de cada operación CRUD
5. Hacen rollback al finalizar (aislamiento entre tests)

Se usa `pytest.fixture(scope="function")` para que cada test tenga un estado limpio.

---

## Gestión de Dependencias — uv

`uv` reemplaza a `pip` + `venv`. Es un resolvedor de dependencias escrito en Rust, ~10-100× más rápido que pip. El archivo `pyproject.toml` declara las dependencias; `uv pip install --system` las instala en el entorno del contenedor.

---

## Decisiones de Diseño

| Decisión | Alternativa | Razón |
|---|---|---|
| psycopg2 directo (sin ORM) | SQLAlchemy / Django ORM | Demostrar el nivel más bajo: SQL puro, cursores, transacciones manuales |
| Polars | Pandas | Velocidad, lazy evaluation, API más ergonómica para ETL |
| Parquet | CSV / JSON | Formato columnar, compresión, eficiencia en lectura parcial |
| Textual | Rich / curses | API declarativa para TUI, componentes reutilizables, soporte de eventos |
| asyncio + aiohttp | threading / requests | Modelo de concurrencia cooperativo sin overhead de threads para I/O-bound |
| uv | pip + venv | Resolución de dependencias ~100× más rápida, reproducible |
