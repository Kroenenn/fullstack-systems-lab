"""
test_scripts.py — Tests de integración para los scripts del Lab 01.

Corre contra la base de datos real del contenedor (no mocks).
Cada test opera sobre una tabla limpia para garantizar aislamiento.

Ejecutar desde el contenedor:
    docker compose exec app pytest tests/ -v
"""

import os
from pathlib import Path

import polars as pl
import psycopg2
import pytest
from psycopg2.extras import RealDictCursor

from scripts.crud_postgres import (
    create_table,
    deactivate_stop,
    delete_stop,
    get_active_stops,
    get_all_stops,
    get_stop_by_code,
    insert_stops,
)


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(scope="session")
def db_conn():
    """
    Conexión a PostgreSQL compartida por todos los tests de la sesión.
    scope="session" significa que se crea una sola vez y se reutiliza,
    en lugar de abrir/cerrar la conexión en cada test individual.
    """
    conn = psycopg2.connect(
        host=os.environ["POSTGRES_HOST"],
        port=os.environ.get("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )
    yield conn
    conn.close()


@pytest.fixture(autouse=True)
def clean_table(db_conn):
    """
    Limpia y recrea la tabla stops antes de cada test.
    autouse=True hace que se aplique automáticamente sin necesidad
    de declararla como parámetro en cada función de test.
    """
    with db_conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS stops")
    db_conn.commit()
    create_table(db_conn)


# ---------------------------------------------------------------------------
# Tests — CRUD
# ---------------------------------------------------------------------------

def test_create_table_creates_stops(db_conn):
    """La tabla stops debe existir después de create_table."""
    with db_conn.cursor() as cur:
        cur.execute("""
            SELECT EXISTS (
                SELECT 1 FROM information_schema.tables
                WHERE table_name = 'stops'
            )
        """)
        exists = cur.fetchone()[0]
    assert exists is True


def test_insert_stops_returns_correct_count(db_conn):
    """insert_stops debe insertar exactamente los registros del listado."""
    insert_stops(db_conn)
    stops = get_all_stops(db_conn)
    assert len(stops) == 5


def test_insert_stops_is_idempotent(db_conn):
    """Insertar dos veces no debe duplicar registros (ON CONFLICT DO NOTHING)."""
    insert_stops(db_conn)
    insert_stops(db_conn)
    stops = get_all_stops(db_conn)
    assert len(stops) == 5


def test_get_stop_by_code_returns_correct_stop(db_conn):
    """get_stop_by_code debe retornar la parada con el código correcto."""
    insert_stops(db_conn)
    stop = get_stop_by_code(db_conn, "STP001")
    assert stop is not None
    assert stop["name"] == "Terminal Central"


def test_get_stop_by_code_returns_none_for_missing(db_conn):
    """get_stop_by_code debe retornar None si el código no existe."""
    insert_stops(db_conn)
    stop = get_stop_by_code(db_conn, "STP999")
    assert stop is None


def test_get_active_stops_excludes_inactive(db_conn):
    """get_active_stops no debe incluir paradas desactivadas."""
    insert_stops(db_conn)
    deactivate_stop(db_conn, "STP003")
    active = get_active_stops(db_conn)
    codes = [s["code"] for s in active]
    assert "STP003" not in codes
    assert len(active) == 4


def test_deactivate_stop_updates_status(db_conn):
    """deactivate_stop debe cambiar is_active a False."""
    insert_stops(db_conn)
    result = deactivate_stop(db_conn, "STP002")
    assert result is True
    stop = get_stop_by_code(db_conn, "STP002")
    assert stop["is_active"] is False


def test_deactivate_stop_returns_false_for_missing(db_conn):
    """deactivate_stop debe retornar False si el código no existe."""
    result = deactivate_stop(db_conn, "STP999")
    assert result is False


def test_delete_stop_removes_record(db_conn):
    """delete_stop debe eliminar la parada de la tabla."""
    insert_stops(db_conn)
    result = delete_stop(db_conn, "STP005")
    assert result is True
    stop = get_stop_by_code(db_conn, "STP005")
    assert stop is None


def test_delete_stop_returns_false_for_missing(db_conn):
    """delete_stop debe retornar False si el código no existe."""
    result = delete_stop(db_conn, "STP999")
    assert result is False


# ---------------------------------------------------------------------------
# Tests — Parquet
# ---------------------------------------------------------------------------

PARQUET_PATH = Path("/app/data/stops_clean.parquet")


@pytest.mark.skipif(
    not PARQUET_PATH.exists(),
    reason="Parquet no generado aún — ejecutar io_formats.py primero",
)
def test_parquet_has_expected_schema():
    """El Parquet debe contener las columnas y tipos definidos en io_formats.py."""
    df = pl.read_parquet(PARQUET_PATH)
    expected_columns = {
        "code", "name", "zone", "latitude",
        "longitude", "is_active", "total_routes",
    }
    assert expected_columns == set(df.columns)


@pytest.mark.skipif(
    not PARQUET_PATH.exists(),
    reason="Parquet no generado aún — ejecutar io_formats.py primero",
)
def test_parquet_contains_only_active_stops():
    """El Parquet solo debe contener paradas activas (is_active=True)."""
    df = pl.read_parquet(PARQUET_PATH)
    assert df.filter(~pl.col("is_active")).is_empty()


@pytest.mark.skipif(
    not PARQUET_PATH.exists(),
    reason="Parquet no generado aún — ejecutar io_formats.py primero",
)
def test_parquet_zone_column_values():
    """La columna zone solo debe contener los valores: norte, centro, sur."""
    df = pl.read_parquet(PARQUET_PATH)
    valid_zones = {"norte", "centro", "sur"}
    actual_zones = set(df["zone"].unique().to_list())
    assert actual_zones.issubset(valid_zones)
