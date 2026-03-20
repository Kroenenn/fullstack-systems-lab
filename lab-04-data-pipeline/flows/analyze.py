"""
Flow: analyze
Demuestra las capacidades de series temporales de TimescaleDB.

Etapas
------
1. seed_vehicle_events  — genera eventos simulados
                          de vehículos (últimas 2 horas)
2. seed_stop_ridership  — genera conteos simulados de pasajeros
3. query_speed_buckets  — velocidad promedio por vehículo en ventanas de 5 min
4. query_peak_stops     — paradas con más abordajes en la última hora
5. query_fleet_summary  — resumen de flota: vehículos activos, velocidad media
"""

import os
import random
from datetime import datetime, timedelta, timezone

import polars as pl
import psycopg2
import psycopg2.extras
from prefect import flow, task, get_run_logger

VEHICLE_IDS = ["BUS-101", "BUS-102",
               "BUS-201", "BUS-301", "BUS-401", "BUS-501"]

# Coordenadas aproximadas del centro de San José para la simulación
BASE_LAT = 9.9337
BASE_LON = -84.0800


def get_connection() -> psycopg2.extensions.connection:
    return psycopg2.connect(os.environ["DATABASE_URL"])


# ── Seed tasks ──────────────────────────────────────────────────────────────

@task(name="seed-vehicle-events")
def seed_vehicle_events(hours_back: int = 2,
                        events_per_vehicle: int = 24) -> int:
    """
    Inserta eventos de posición simulados en la hypertable vehicle_events.
    Cada vehículo genera `events_per_vehicle` eventos distribuidos en
    los últimos `hours_back` horas.
    """
    logger = get_run_logger()
    now = datetime.now(tz=timezone.utc)
    interval = timedelta(hours=hours_back) / events_per_vehicle

    rows = []
    for vid in VEHICLE_IDS:
        lat, lon = BASE_LAT, BASE_LON
        for i in range(events_per_vehicle):
            recorded_at = now - timedelta(hours=hours_back) + interval * i
            # Movimiento aleatorio pequeño (≈ 200 m por paso)
            lat += random.uniform(-0.001, 0.001)
            lon += random.uniform(-0.001, 0.001)
            speed = random.uniform(0, 60)
            heading = random.uniform(0, 360)
            rows.append((recorded_at, vid, lat, lon, speed, heading))

    sql = """
        INSERT INTO vehicle_events
            (recorded_at, vehicle_id, latitude, longitude, speed_kmh, heading)
        VALUES %s
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, sql, rows)
        conn.commit()

    logger.info(f"  vehicle_events: {len(rows)} eventos simulados insertados.")
    return len(rows)


@task(name="seed-stop-ridership")
def seed_stop_ridership(hours_back: int = 2,
                        stop_ids: list[str] | None = None) -> int:
    """
    Inserta conteos de pasajeros simulados en la hypertable stop_ridership.
    Se generan registros cada 15 minutos para cada parada.
    """
    logger = get_run_logger()

    # Obtener stop_ids desde la BD si no se pasan explícitamente
    if stop_ids is None:
        with get_connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT stop_id FROM stops LIMIT 10")
                stop_ids = [r[0] for r in cur.fetchall()]

    now = datetime.now(tz=timezone.utc)
    rows = []
    for sid in stop_ids:
        ts = now - timedelta(hours=hours_back)
        while ts < now:
            boardings = random.randint(0, 30)
            alightings = random.randint(0, 30)
            rows.append((ts, sid, "R01", boardings, alightings))
            ts += timedelta(minutes=15)

    sql = """
        INSERT INTO stop_ridership
            (recorded_at, stop_id, route_id, boardings, alightings)
        VALUES %s
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            psycopg2.extras.execute_values(cur, sql, rows)
        conn.commit()

    logger.info("  stop_ridership: "
                f"{len(rows)} registros simulados insertados.")
    return len(rows)


# ── Analysis tasks ───────────────────────────────────────────────────────────

@task(name="query-speed-buckets")
def query_speed_buckets(window_minutes: int = 5) -> pl.DataFrame:
    """
    Velocidad promedio por vehículo en ventanas de `window_minutes` minutos
    usando la función time_bucket() de TimescaleDB.
    """
    logger = get_run_logger()
    sql = f"""
        SELECT
            time_bucket('{window_minutes} minutes', recorded_at) AS bucket,
            vehicle_id,
            ROUND(AVG(speed_kmh)::NUMERIC, 1)                    AS avg_speed_kmh,
            COUNT(*)                                              AS samples
        FROM vehicle_events
        WHERE recorded_at > NOW() - INTERVAL '2 hours'
        GROUP BY bucket, vehicle_id
        ORDER BY bucket DESC, vehicle_id
        LIMIT 30
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            rows = cur.fetchall()

    df = pl.DataFrame([dict(r) for r in rows])
    logger.info(f"  speed_buckets: {df.shape[0]} filas")
    logger.info(f"\n{df}")
    return df


@task(name="query-peak-stops")
def query_peak_stops(top_n: int = 5) -> pl.DataFrame:
    """
    Paradas con mayor cantidad de abordajes en la última hora.
    Combina la hypertable stop_ridership con la tabla de referencia stops.
    """
    logger = get_run_logger()
    sql = f"""
        SELECT
            sr.stop_id,
            s.stop_name,
            SUM(sr.boardings)  AS total_boardings,
            SUM(sr.alightings) AS total_alightings
        FROM stop_ridership sr
        JOIN stops s USING (stop_id)
        WHERE sr.recorded_at > NOW() - INTERVAL '1 hour'
        GROUP BY sr.stop_id, s.stop_name
        ORDER BY total_boardings DESC
        LIMIT {top_n}
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            rows = cur.fetchall()

    df = pl.DataFrame([dict(r) for r in rows])
    logger.info(f"  peak_stops (top {top_n}):\n{df}")
    return df


@task(name="query-fleet-summary")
def query_fleet_summary() -> dict:
    """
    Resumen de flota en los últimos 30 minutos:
    vehículos activos, velocidad media y máxima.
    """
    logger = get_run_logger()
    sql = """
        SELECT
            COUNT(DISTINCT vehicle_id)        AS active_vehicles,
            ROUND(AVG(speed_kmh)::NUMERIC, 1) AS avg_speed_kmh,
            ROUND(MAX(speed_kmh)::NUMERIC, 1) AS max_speed_kmh
        FROM vehicle_events
        WHERE recorded_at > NOW() - INTERVAL '30 minutes'
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(sql)
            row = cur.fetchone()

    summary = dict(row)
    logger.info(f"  fleet_summary: {summary}")
    return summary


# ── Flow ────────────────────────────────────────────────────────────────────

@flow(name="analyze-timescale", log_prints=True)
def analyze_timescale() -> dict:
    """
    Popula las hypertables con datos simulados y ejecuta queries de análisis
    que demuestran las capacidades de series temporales de TimescaleDB.
    """
    logger = get_run_logger()
    logger.info("=== Iniciando análisis TimescaleDB ===")

    seed_vehicle_events()
    seed_stop_ridership()

    speed_df = query_speed_buckets(window_minutes=5)
    peak_df = query_peak_stops(top_n=5)
    summary = query_fleet_summary()

    results = {
        "speed_buckets_rows": speed_df.shape[0],
        "peak_stops_rows": peak_df.shape[0],
        "fleet_summary": summary,
    }
    logger.info(f"=== Análisis completado: {results} ===")
    return results


if __name__ == "__main__":
    analyze_timescale()
