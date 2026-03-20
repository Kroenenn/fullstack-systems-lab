"""
Flow: transform
Transformaciones con Polars sobre los datos GTFS ya ingestados.

Produce
-------
- Estadísticas por ruta: cantidad de paradas, viajes y frecuencia de servicio
- Paradas más concurridas (cantidad de viajes que las sirven)
- Exportación a Parquet en data/processed/
"""

import os
from pathlib import Path

import polars as pl
import psycopg2
import psycopg2.extras
from prefect import flow, task, get_run_logger

OUTPUT_DIR = Path(__file__).parent.parent / "data" / "processed"


def get_connection() -> psycopg2.extensions.connection:
    return psycopg2.connect(os.environ["DATABASE_URL"])


# ── Tasks ────────────────────────────────────────────────────────────────────

@task(name="fetch-table")
def fetch_table(table: str) -> pl.DataFrame:
    """Lee una tabla completa de TimescaleDB
    y la retorna como DataFrame de Polars."""
    logger = get_run_logger()
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(f"SELECT * FROM {table}")  # noqa: S608
            rows = cur.fetchall()
    df = pl.DataFrame([dict(r) for r in rows])
    logger.info(f"  {table}: {df.shape[0]} filas leídas.")
    return df


@task(name="compute-route-stats")
def compute_route_stats(
    routes: pl.DataFrame,
    trips: pl.DataFrame,
    stop_times: pl.DataFrame,
) -> pl.DataFrame:
    """
    Por cada ruta calcula:
    - total_trips     : cantidad de viajes programados
    - total_stops     : paradas únicas que sirve la ruta
    - avg_stops_trip  : promedio de paradas por viaje
    """
    logger = get_run_logger()

    # Paradas por viaje
    stops_per_trip = (
        stop_times
        .group_by("trip_id")
        .agg(pl.len().alias("stop_count"))
    )

    # Unir trips → stops_per_trip → routes
    trips_with_stops = trips.join(stops_per_trip, on="trip_id", how="left")

    route_stats = (
        trips_with_stops
        .group_by("route_id")
        .agg(
            pl.len().alias("total_trips"),
            pl.col("stop_count").sum().alias("total_stop_visits"),
            pl.col("stop_count").mean().round(1).alias("avg_stops_trip"),
        )
        .join(
            routes.select(["route_id", "route_short_name", "route_long_name"]),
            on="route_id",
        )
        .sort("total_trips", descending=True)
    )

    logger.info(f"  route_stats: {route_stats.shape[0]} rutas procesadas.")
    return route_stats


@task(name="compute-busiest-stops")
def compute_busiest_stops(
    stops: pl.DataFrame,
    stop_times: pl.DataFrame,
) -> pl.DataFrame:
    """
    Paradas ordenadas por cantidad de visitas de viajes (trips que las sirven).
    Útil para identificar nodos de alta demanda en la red.
    """
    logger = get_run_logger()

    visit_counts = (
        stop_times
        .group_by("stop_id")
        .agg(pl.len().alias("trip_visits"))
    )

    busiest = (
        stops
        .join(visit_counts, on="stop_id", how="left")
        .with_columns(pl.col("trip_visits").fill_null(0))
        .sort("trip_visits", descending=True)
        .select(["stop_id", "stop_name", "stop_lat", "stop_lon",
                 "zone_id", "trip_visits"])
    )

    logger.info(
        f"  busiest_stops: top parada = "
        f"{busiest[0, 'stop_name']} ({busiest[0, 'trip_visits']} visitas)"
    )
    return busiest


@task(name="compute-service-frequency")
def compute_service_frequency(
    trips: pl.DataFrame,
    stop_times: pl.DataFrame,
) -> pl.DataFrame:
    """
    Frecuencia de servicio por ruta y dirección:
    cantidad de viajes por franja horaria (mañana / mediodía / tarde).
    """
    logger = get_run_logger()

    # Hora de salida = hora del primer stop_sequence del viaje
    first_departure = (
        stop_times
        .sort("stop_sequence")
        .group_by("trip_id")
        .agg(pl.col("departure_time").first().alias("departure_time"))
    )

    # Extraer hora (HH de "HH:MM:SS")
    first_departure = first_departure.with_columns(
        pl.col("departure_time").str.slice(0, 2).cast(pl.Int32).alias("hour")
    )

    trips_with_hour = trips.join(first_departure, on="trip_id", how="left")

    frequency = (
        trips_with_hour
        .with_columns(
            pl.when(pl.col("hour") < 12)
            .then(pl.lit("mañana"))
            .when(pl.col("hour") < 17)
            .then(pl.lit("mediodía"))
            .otherwise(pl.lit("tarde"))
            .alias("period")
        )
        .group_by(["route_id", "direction_id", "period"])
        .agg(pl.len().alias("trip_count"))
        .sort(["route_id", "direction_id", "period"])
    )

    logger.info(f"  service_frequency: {frequency.shape[0]} filas.")
    return frequency


@task(name="export-parquet")
def export_parquet(df: pl.DataFrame, name: str) -> Path:
    """Exporta un DataFrame a Parquet en data/processed/."""
    logger = get_run_logger()
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    path = OUTPUT_DIR / f"{name}.parquet"
    df.write_parquet(path)
    logger.info(f"  Exportado: {path} ({path.stat().st_size // 1024} KB)")
    return path


# ── Flow ─────────────────────────────────────────────────────────────────────

@flow(name="transform-gtfs", log_prints=True)
def transform_gtfs() -> dict[str, str]:
    """
    Transforma los datos GTFS ya cargados en TimescaleDB y exporta
    estadísticas en formato Parquet para análisis posterior.
    """
    logger = get_run_logger()
    logger.info("=== Iniciando transformación GTFS ===")

    routes = fetch_table("routes")
    trips = fetch_table("trips")
    stops = fetch_table("stops")
    stop_times = fetch_table("stop_times")

    route_stats = compute_route_stats(routes, trips, stop_times)
    busiest_stops = compute_busiest_stops(stops, stop_times)
    service_freq = compute_service_frequency(trips, stop_times)

    paths = {
        "route_stats": str(export_parquet(route_stats, "route_stats")),
        "busiest_stops": str(export_parquet(busiest_stops, "busiest_stops")),
        "service_frequency": str(export_parquet(service_freq,
                                                "service_frequency")),
    }

    logger.info(f"=== Transformación completada. Archivos: {paths} ===")
    return paths


if __name__ == "__main__":
    transform_gtfs()
