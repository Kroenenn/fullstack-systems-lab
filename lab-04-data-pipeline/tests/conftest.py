"""
Fixtures compartidas para el Lab 04.

Estrategia de aislamiento
--------------------------
- El schema se aplica una sola vez por sesión (scope="session").
- Antes de cada test se truncan todas las tablas de datos para garantizar
  un estado limpio sin dependencias entre tests.
- Los flows de Prefect se ejecutan en modo local (sin servidor) estableciendo
  PREFECT_API_URL vacío antes de importar cualquier módulo de Prefect.
"""

import os
from pathlib import Path

import psycopg2
import pytest

# Forzar ejecución local de Prefect sin servidor
os.environ.setdefault("PREFECT_API_URL", "")

SCHEMA_FILE = Path(__file__).parent.parent / "models" / "timescale_schema.sql"

# Tablas en orden inverso al de FK para poder truncar sin conflictos
TRUNCATE_ORDER = [
    "vehicle_events",
    "stop_ridership",
    "stop_times",
    "trips",
    "calendar",
    "stops",
    "routes",
]


@pytest.fixture(scope="session")
def db_url() -> str:
    url = os.environ.get("DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL no definida — "
                    "requiere TimescaleDB en Docker.")
    return url


@pytest.fixture(scope="session", autouse=True)
def apply_schema(db_url: str) -> None:
    """Crea tablas e hypertables una sola vez por sesión de tests."""
    sql = SCHEMA_FILE.read_text()
    conn = psycopg2.connect(db_url)
    conn.autocommit = True
    with conn.cursor() as cur:
        cur.execute(sql)
    conn.close()


@pytest.fixture(autouse=True)
def clean_tables(db_url: str):
    """Trunca todas las tablas antes de cada test."""
    yield
    conn = psycopg2.connect(db_url)
    with conn.cursor() as cur:
        for table in TRUNCATE_ORDER:
            cur.execute(f"TRUNCATE TABLE {table} CASCADE")  # noqa: S608
    conn.commit()
    conn.close()


@pytest.fixture
def db_conn(db_url: str):
    """Conexión psycopg2 lista para usar en tests individuales."""
    conn = psycopg2.connect(db_url)
    yield conn
    conn.close()
