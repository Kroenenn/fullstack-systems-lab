"""
Flow: ingest_gtfs
Lectura de archivos GTFS → validación de schema → carga a TimescaleDB.

Etapas
------
1. apply_schema   — crea tablas e hypertables si no existen
2. read_gtfs_file — lee cada .txt con Polars
3. validate_file  — comprueba columnas obligatorias
4. load_*         — inserta en la tabla correspondiente con COPY (bulk insert)
"""

import os
from pathlib import Path

import polars as pl
import psycopg2
import psycopg2.extras
from prefect import flow, task, get_run_logger

GTFS_DIR = Path(__file__).parent.parent / "data" / "sample_gtfs"
SCHEMA_FILE = Path(__file__).parent.parent / "models" / "timescale_schema.sql"

REQUIRED_COLUMNS = {
    "stops": {"stop_id", "stop_name", "stop_lat", "stop_lon"},
    "routes": {"route_id", "route_short_name", "route_long_name", "route_type"},
    "trips": {"trip_id", "route_id", "service_id"},
    "stop_times": {"trip_id", "stop_id", "stop_sequence", "arrival_time", "departure_time"},
    "calendar": {
        "service_id", "monday", "tuesday", "wednesday",
        "thursday", "friday", "saturday", "sunday",
        "start_date", "end_date",
    },
}


def get_connection() -> psycopg2.extensions.connection:
    return psycopg2.connect(os.environ["DATABASE_URL"])


# ── Tasks ────────────────────────────────────────────────────────────────────

@task(name="apply-schema", retries=2, retry_delay_seconds=5)
def apply_schema() -> None:
    logger = get_run_logger()
    sql = SCHEMA_FILE.read_text()
    with get_connection() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute(sql)
    logger.info("Schema aplicado correctamente.")


@task(name="read-gtfs-file")
def read_gtfs_file(name: str) -> pl.DataFrame:
    """Lee un archivo GTFS (.txt) con Polars y retorna un DataFrame."""
    logger = get_run_logger()
    path = GTFS_DIR / f"{name}.txt"
    # todo como texto inicialmente
    df = pl.read_csv(path, infer_schema_length=0)
    logger.info(f"  {name}.txt → {df.shape[0]} filas, {df.shape[1]} columnas")
    return df


@task(name="validate-gtfs-file")
def validate_file(df: pl.DataFrame, name: str) -> pl.DataFrame:
    """Verifica que el DataFrame contenga
    las columnas obligatorias del spec GTFS."""
    logger = get_run_logger()
    required = REQUIRED_COLUMNS[name]
    actual = set(df.columns)
    missing = required - actual
    if missing:
        raise ValueError(f"{name}.txt faltan columnas: {missing}")
    logger.info(f"  {name}.txt validado — columnas OK.")
    return df


@task(name="load-stops", retries=1)
def load_stops(df: pl.DataFrame) -> int:
    logger = get_run_logger()
    rows = [
        (
            row["stop_id"],
            row["stop_name"],
            float(row["stop_lat"]),
            float(row["stop_lon"]),
            row.get("zone_id"),
            int(row["wheelchair_boarding"]) if row.get("wheelchair_boarding") else 0,
        )
        for row in df.to_dicts()
    ]
    sql = """
        INSERT INTO stops (stop_id, stop_name, stop_lat, stop_lon, zone_id, wheelchair)
        VALUES %s
        ON CONFLICT (stop_id) DO UPDATE SET
            stop_name  = EXCLUDED.stop_name,
            stop_lat   = EXCLUDED.stop_lat,
            stop_lon   = EXCLUDED.stop_lon,
            zone_id    = EXCLUDED.zone_id,
            wheelchair = EXCLUDED.wheelchair
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, sql, rows)
        conn.commit()
    logger.info(f"  stops: {len(rows)} filas insertadas / actualizadas.")
    return len(rows)


@task(name="load-routes", retries=1)
def load_routes(df: pl.DataFrame) -> int:
    logger = get_run_logger()
    rows = [
        (
            row["route_id"],
            row["route_short_name"],
            row["route_long_name"],
            int(row["route_type"]),
            row.get("route_color"),
            row.get("route_text_color"),
        )
        for row in df.to_dicts()
    ]
    sql = """
        INSERT INTO routes
            (route_id, route_short_name, route_long_name, route_type,
             route_color, route_text_color)
        VALUES %s
        ON CONFLICT (route_id) DO UPDATE SET
            route_short_name = EXCLUDED.route_short_name,
            route_long_name  = EXCLUDED.route_long_name,
            route_type       = EXCLUDED.route_type,
            route_color      = EXCLUDED.route_color,
            route_text_color = EXCLUDED.route_text_color
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, sql, rows)
        conn.commit()
    logger.info(f"  routes: {len(rows)} filas insertadas / actualizadas.")
    return len(rows)


@task(name="load-calendar", retries=1)
def load_calendar(df: pl.DataFrame) -> int:
    logger = get_run_logger()
    bool_cols = ["monday", "tuesday", "wednesday", "thursday",
                 "friday", "saturday", "sunday"]
    rows = [
        (
            row["service_id"],
            *[row[c] == "1" for c in bool_cols],
            row["start_date"],
            row["end_date"],
        )
        for row in df.to_dicts()
    ]
    sql = """
        INSERT INTO calendar
            (service_id, monday, tuesday, wednesday, thursday,
             friday, saturday, sunday, start_date, end_date)
        VALUES %s
        ON CONFLICT (service_id) DO NOTHING
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, sql, rows)
        conn.commit()
    logger.info(f"  calendar: {len(rows)} filas insertadas.")
    return len(rows)


@task(name="load-trips", retries=1)
def load_trips(df: pl.DataFrame) -> int:
    logger = get_run_logger()
    rows = [
        (
            row["trip_id"],
            row["route_id"],
            row["service_id"],
            row.get("trip_headsign"),
            int(row["direction_id"]) if row.get("direction_id") else None,
        )
        for row in df.to_dicts()
    ]
    sql = """
        INSERT INTO trips (trip_id, route_id, service_id, trip_headsign, direction_id)
        VALUES %s
        ON CONFLICT (trip_id) DO UPDATE SET
            trip_headsign = EXCLUDED.trip_headsign,
            direction_id  = EXCLUDED.direction_id
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, sql, rows)
        conn.commit()
    logger.info(f"  trips: {len(rows)} filas insertadas / actualizadas.")
    return len(rows)


@task(name="load-stop-times", retries=1)
def load_stop_times(df: pl.DataFrame) -> int:
    logger = get_run_logger()
    rows = [
        (
            row["trip_id"],
            row["stop_id"],
            int(row["stop_sequence"]),
            row["arrival_time"],
            row["departure_time"],
        )
        for row in df.to_dicts()
    ]
    sql = """
        INSERT INTO stop_times
            (trip_id, stop_id, stop_sequence, arrival_time, departure_time)
        VALUES %s
        ON CONFLICT (trip_id, stop_sequence) DO UPDATE SET
            stop_id        = EXCLUDED.stop_id,
            arrival_time   = EXCLUDED.arrival_time,
            departure_time = EXCLUDED.departure_time
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, sql, rows)
        conn.commit()
    logger.info(f"  stop_times: {len(rows)} filas insertadas / actualizadas.")
    return len(rows)


# ── Flow ─────────────────────────────────────────────────────────────────────

@flow(name="ingest-gtfs", log_prints=True)
def ingest_gtfs(gtfs_dir: str | None = None) -> dict[str, int]:
    """
    Pipeline principal de ingesta GTFS.

    Orden de carga respeta las foreign keys:
    stops → routes → calendar → trips → stop_times
    """
    logger = get_run_logger()
    logger.info("=== Iniciando ingesta GTFS ===")

    apply_schema()

    # Lectura y validación en paralelo (sin dependencias entre sí)
    stops_df = read_gtfs_file("stops")
    routes_df = read_gtfs_file("routes")
    calendar_df = read_gtfs_file("calendar")
    trips_df = read_gtfs_file("trips")
    stop_times_df = read_gtfs_file("stop_times")

    stops_df = validate_file(stops_df, "stops")
    routes_df = validate_file(routes_df, "routes")
    calendar_df = validate_file(calendar_df, "calendar")
    trips_df = validate_file(trips_df, "trips")
    stop_times_df = validate_file(stop_times_df, "stop_times")

    # Carga en orden (respeta FK)
    n_stops = load_stops(stops_df)
    n_routes = load_routes(routes_df)
    n_calendar = load_calendar(calendar_df)
    n_trips = load_trips(trips_df)
    n_stop_times = load_stop_times(stop_times_df)

    summary = {
        "stops": n_stops,
        "routes": n_routes,
        "calendar": n_calendar,
        "trips": n_trips,
        "stop_times": n_stop_times,
    }
    logger.info(f"=== Ingesta completada: {summary} ===")
    return summary


if __name__ == "__main__":
    ingest_gtfs()
