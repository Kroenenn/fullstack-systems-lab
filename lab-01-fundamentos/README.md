# Lab 01 — Fundamentos: Python · PostgreSQL · Docker · Textual

## Descripción

Laboratorio de fundamentos que cubre los bloques base del stack backend: conexión a base de datos relacional, manejo de formatos de datos, programación asíncrona, interfaz de terminal y testing. Todo el entorno corre dentro de contenedores Docker; el único requisito en el host es Docker Desktop.

**Mini-proyecto:** pipeline que lee un CSV de paradas de transporte público, lo carga en PostgreSQL, lo transforma y exporta como Parquet con Polars, e incluye un dashboard TUI con Textual para inspección de datos desde la terminal.

---

## Tecnologías

| Tecnología | Rol en el lab |
|---|---|
| Python 3.12 | Lenguaje principal |
| PostgreSQL 16 | Base de datos relacional |
| psycopg2 | Driver de conexión Python → PostgreSQL |
| Polars | Transformación de datos y exportación Parquet |
| Textual | Dashboard TUI (terminal user interface) |
| asyncio | Demo de programación asíncrona |
| pytest | Framework de testing |
| uv | Gestión de dependencias y entorno Python |
| Docker / Compose | Contenedores e infraestructura local |

---

## Estructura

```
lab-01-fundamentos/
├── docker-compose.yml       # PostgreSQL + contenedor Python
├── Dockerfile               # Imagen Python con uv y dependencias
├── pyproject.toml           # Dependencias del proyecto (gestionado con uv)
├── scripts/
│   ├── crud_postgres.py     # Conexión y operaciones CRUD con psycopg2
│   ├── io_formats.py        # Lectura CSV → transformación Polars → escritura Parquet
│   ├── async_demo.py        # Demostración de asyncio (fetch concurrente de URLs)
│   └── tui_dashboard.py     # Dashboard interactivo con Textual
├── tests/
│   └── test_scripts.py      # Tests con pytest y fixtures
├── docs/
│   └── architecture.md      # Arquitectura, flujo de datos y decisiones de diseño
└── README.md
```

---

## Variables de entorno

Crear un archivo `.env` en esta carpeta basándose en el siguiente ejemplo:

```env
POSTGRES_HOST=db
POSTGRES_PORT=5432
POSTGRES_DB=lab01
POSTGRES_USER=lab01_user
POSTGRES_PASSWORD=lab01_pass
```

> En el contexto de Docker Compose el host es el nombre del servicio (`db`). Para conexiones desde fuera del contenedor utilizar `localhost`.

---

## Ejecución

### 1. Levantar el entorno

Desde la raíz del repositorio, iniciar Docker Desktop:

```bash
python docker_ctl.py
# Opción 1 → Iniciar entorno
```

Luego, desde esta carpeta:

```bash
docker compose up -d
```

Verificar que los servicios estén activos:

```bash
docker compose ps
```

### 2. Ejecutar los scripts

Los scripts se ejecutan dentro del contenedor `app`:

```bash
# CRUD con PostgreSQL
docker compose exec app python scripts/crud_postgres.py

# Conversión CSV → Polars → Parquet
docker compose exec app python scripts/io_formats.py

# Demo asyncio
docker compose exec app python scripts/async_demo.py

# Dashboard TUI
docker compose exec app python scripts/tui_dashboard.py
```

### 3. Ejecutar los tests

```bash
docker compose exec app pytest tests/ -v
```

### 4. Detener el entorno

```bash
docker compose down
```

Para liberar la RAM de WSL2 al terminar la sesión de trabajo:

```bash
python docker_ctl.py
# Opción 2 → Apagar todo
```

---

## Qué demuestra este laboratorio

- Conexión y operaciones CRUD sobre PostgreSQL desde Python con psycopg2
- Lectura de CSV, transformación con Polars y escritura de Parquet
- Patrones básicos de programación asíncrona con asyncio
- Construcción de interfaces de terminal con Textual
- Testing con pytest: fixtures, parametrización y cobertura básica
- Gestión de dependencias con uv y containerización con Docker Compose
