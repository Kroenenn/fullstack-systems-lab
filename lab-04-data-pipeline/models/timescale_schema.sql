-- ============================================================
-- Lab 04 — TimescaleDB Schema
-- Dominio: SIMOVI — Sistema de Monitoreo de Vehículos
-- ============================================================

-- Extensión requerida por TimescaleDB
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- ============================================================
-- Tablas normales (datos de referencia GTFS)
-- ============================================================

CREATE TABLE IF NOT EXISTS stops (
    stop_id      TEXT PRIMARY KEY,
    stop_name    TEXT NOT NULL,
    stop_lat     DOUBLE PRECISION NOT NULL,
    stop_lon     DOUBLE PRECISION NOT NULL,
    zone_id      TEXT,
    wheelchair   SMALLINT DEFAULT 0  -- 0=sin info, 1=accesible, 2=no accesible
);

CREATE TABLE IF NOT EXISTS routes (
    route_id         TEXT PRIMARY KEY,
    route_short_name TEXT NOT NULL,
    route_long_name  TEXT NOT NULL,
    route_type       SMALLINT NOT NULL,  -- 3 = bus
    route_color      TEXT,
    route_text_color TEXT
);

CREATE TABLE IF NOT EXISTS trips (
    trip_id       TEXT PRIMARY KEY,
    route_id      TEXT NOT NULL REFERENCES routes(route_id),
    service_id    TEXT NOT NULL,
    trip_headsign TEXT,
    direction_id  SMALLINT  -- 0 = ida, 1 = vuelta
);

CREATE TABLE IF NOT EXISTS stop_times (
    trip_id        TEXT    NOT NULL REFERENCES trips(trip_id),
    stop_id        TEXT    NOT NULL REFERENCES stops(stop_id),
    stop_sequence  INTEGER NOT NULL,
    arrival_time   TEXT    NOT NULL,   -- HH:MM:SS (puede superar 24h en GTFS)
    departure_time TEXT    NOT NULL,
    PRIMARY KEY (trip_id, stop_sequence)
);

CREATE TABLE IF NOT EXISTS calendar (
    service_id TEXT    PRIMARY KEY,
    monday     BOOLEAN NOT NULL,
    tuesday    BOOLEAN NOT NULL,
    wednesday  BOOLEAN NOT NULL,
    thursday   BOOLEAN NOT NULL,
    friday     BOOLEAN NOT NULL,
    saturday   BOOLEAN NOT NULL,
    sunday     BOOLEAN NOT NULL,
    start_date DATE    NOT NULL,
    end_date   DATE    NOT NULL
);

-- ============================================================
-- Hypertables (series temporales)
-- ============================================================

-- Eventos de posición de vehículos en tiempo real.
-- Equivalente a lo que ingería el MQTT consumer en Lab 03,
-- pero persistido en TimescaleDB para análisis histórico.
CREATE TABLE IF NOT EXISTS vehicle_events (
    recorded_at TIMESTAMPTZ      NOT NULL,
    vehicle_id  TEXT             NOT NULL,
    trip_id     TEXT,
    stop_id     TEXT,
    latitude    DOUBLE PRECISION NOT NULL,
    longitude   DOUBLE PRECISION NOT NULL,
    speed_kmh   REAL,
    heading     REAL,
    occupancy   SMALLINT         -- 0=vacío … 5=lleno
);

SELECT create_hypertable(
    'vehicle_events',
    'recorded_at',
    if_not_exists       => TRUE,
    chunk_time_interval => INTERVAL '1 day'
);

CREATE INDEX IF NOT EXISTS idx_vehicle_events_vehicle_id
    ON vehicle_events (vehicle_id, recorded_at DESC);

-- Conteo de pasajeros por parada (integración con torniquetes / datos simulados).
CREATE TABLE IF NOT EXISTS stop_ridership (
    recorded_at TIMESTAMPTZ NOT NULL,
    stop_id     TEXT        NOT NULL,
    route_id    TEXT        NOT NULL,
    boardings   INTEGER     NOT NULL DEFAULT 0,
    alightings  INTEGER     NOT NULL DEFAULT 0
);

SELECT create_hypertable(
    'stop_ridership',
    'recorded_at',
    if_not_exists       => TRUE,
    chunk_time_interval => INTERVAL '1 day'
);

CREATE INDEX IF NOT EXISTS idx_stop_ridership_stop_id
    ON stop_ridership (stop_id, recorded_at DESC);

-- ============================================================
-- Vista: velocidad promedio por vehículo en ventanas de 5 min
-- Ejemplo de uso de time_bucket()
-- ============================================================

CREATE OR REPLACE VIEW vehicle_speed_buckets AS
SELECT
    time_bucket('5 minutes', recorded_at)  AS bucket,
    vehicle_id,
    ROUND(AVG(speed_kmh)::NUMERIC, 1)      AS avg_speed_kmh,
    COUNT(*)                               AS sample_count
FROM vehicle_events
GROUP BY bucket, vehicle_id
ORDER BY bucket DESC, vehicle_id;
