"""
Tests de integración para los tres flows del Lab 04.

Todos los tests usan TimescaleDB real (sin mocks).
El fixture `clean_tables` en conftest garantiza aislamiento entre tests.
"""

from pathlib import Path

import polars as pl
import psycopg2.extras

from flows.ingest_gtfs import ingest_gtfs
from flows.transform import transform_gtfs
from flows.analyze import analyze_timescale, VEHICLE_IDS

OUTPUT_DIR = Path(__file__).parent.parent / "data" / "processed"


# ── Helpers ──────────────────────────────────────────────────────────────────

def count_rows(conn, table: str) -> int:
    with conn.cursor() as cur:
        cur.execute(f"SELECT COUNT(*) FROM {table}")  # noqa: S608
        return cur.fetchone()[0]


# ── ingest_gtfs ──────────────────────────────────────────────────────────────

class TestIngestGtfs:

    def test_returns_counts_for_all_entities(self):
        result = ingest_gtfs()
        assert set(result.keys()) == {"stops", "routes",
                                      "calendar", "trips", "stop_times"}

    def test_loads_correct_row_counts(self, db_conn):
        ingest_gtfs()
        assert count_rows(db_conn, "stops") == 23
        assert count_rows(db_conn, "routes") == 5
        assert count_rows(db_conn, "calendar") == 3
        assert count_rows(db_conn, "trips") == 25

    def test_stop_times_loaded(self, db_conn):
        result = ingest_gtfs()
        assert result["stop_times"] > 0
        assert count_rows(db_conn, "stop_times") == result["stop_times"]

    def test_stops_have_valid_coordinates(self, db_conn):
        ingest_gtfs()
        with db_conn.cursor(
                        cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT stop_lat, stop_lon FROM stops")
            rows = cur.fetchall()
        for row in rows:
            assert 8.0 < row["stop_lat"] < 12.0, "Latitud fuera del rango de Costa Rica"
            assert -86.0 < row["stop_lon"] < -82.0, "Longitud fuera del rango de Costa Rica"

    def test_idempotent_second_run_does_not_duplicate(self, db_conn):
        """Correr el flow dos veces no debe
        duplicar registros (ON CONFLICT DO UPDATE)."""
        ingest_gtfs()
        ingest_gtfs()
        assert count_rows(db_conn, "stops") == 23
        assert count_rows(db_conn, "routes") == 5
        assert count_rows(db_conn, "trips") == 25

    def test_foreign_keys_are_consistent(self, db_conn):
        """Todos los trip_id en stop_times deben existir en trips."""
        ingest_gtfs()
        with db_conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*) FROM stop_times st
                LEFT JOIN trips t USING (trip_id)
                WHERE t.trip_id IS NULL
            """)
            orphaned = cur.fetchone()[0]
        assert orphaned == 0, f"{orphaned} stop_times sin trip padre"


# ── transform_gtfs ───────────────────────────────────────────────────────────

class TestTransformGtfs:

    def setup_method(self):
        """Ingesta previa necesaria para tener datos que transformar."""
        ingest_gtfs()

    def test_creates_parquet_files(self):
        transform_gtfs()
        for name in ("route_stats", "busiest_stops", "service_frequency"):
            path = OUTPUT_DIR / f"{name}.parquet"
            assert path.exists(), f"Parquet no creado: {path}"
            assert path.stat().st_size > 0

    def test_route_stats_covers_all_routes(self):
        transform_gtfs()
        df = pl.read_parquet(OUTPUT_DIR / "route_stats.parquet")
        assert df.shape[0] == 5  # 5 rutas en el feed de ejemplo
        assert "route_id" in df.columns
        assert "total_trips" in df.columns
        assert "avg_stops_trip" in df.columns

    def test_busiest_stops_sorted_descending(self):
        transform_gtfs()
        df = pl.read_parquet(OUTPUT_DIR / "busiest_stops.parquet")
        visits = df["trip_visits"].to_list()
        assert visits == sorted(visits, reverse=True), "busiest_stops no está ordenado"

    def test_busiest_stops_covers_all_stops(self):
        transform_gtfs()
        df = pl.read_parquet(OUTPUT_DIR / "busiest_stops.parquet")
        assert df.shape[0] == 23  # 23 paradas en el feed de ejemplo

    def test_service_frequency_has_valid_periods(self):
        transform_gtfs()
        df = pl.read_parquet(OUTPUT_DIR / "service_frequency.parquet")
        valid_periods = {"mañana", "mediodía", "tarde"}
        actual_periods = set(df["period"].to_list())
        assert actual_periods.issubset(valid_periods)


# ── analyze_timescale ────────────────────────────────────────────────────────

class TestAnalyzeTimescale:

    def setup_method(self):
        """Ingesta previa necesaria para tener stop_ids válidos."""
        ingest_gtfs()

    def test_seeds_vehicle_events(self, db_conn):
        analyze_timescale()
        count = count_rows(db_conn, "vehicle_events")
        # 6 vehículos × 24 eventos = 144 eventos esperados
        assert count == len(VEHICLE_IDS) * 24

    def test_seeds_stop_ridership(self, db_conn):
        analyze_timescale()
        count = count_rows(db_conn, "stop_ridership")
        assert count > 0

    def test_returns_fleet_summary_keys(self):
        result = analyze_timescale()
        summary = result["fleet_summary"]
        assert "active_vehicles" in summary
        assert "avg_speed_kmh" in summary
        assert "max_speed_kmh" in summary

    def test_fleet_summary_active_vehicles(self):
        result = analyze_timescale()
        active = result["fleet_summary"]["active_vehicles"]
        assert 0 < active <= len(VEHICLE_IDS)

    def test_speed_buckets_returns_rows(self):
        result = analyze_timescale()
        assert result["speed_buckets_rows"] > 0

    def test_vehicle_events_have_valid_coordinates(self, db_conn):
        analyze_timescale()
        with db_conn.cursor(
                        cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute("SELECT latitude, "
                        "longitude FROM vehicle_events LIMIT 50")
            rows = cur.fetchall()
        for row in rows:
            # Los eventos simulados parten del centro de San José
            # con drift ±0.001° por paso × 24 pasos = ±0.024° máximo
            assert 9.85 < row["latitude"] < 10.02
            assert -84.20 < row["longitude"] < -83.95
