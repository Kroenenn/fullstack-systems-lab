/// Tests de integración para el crate rust-ingestor.
///
/// Los tests de validación no requieren servicios externos — cubren la lógica
/// de negocio pura de `VehiclePosition::validate()`.
///
/// Los tests que necesitan Redis o NanoMQ están marcados con `#[ignore]` y
/// requieren el stack de Docker levantado: `docker compose up -d`
use rust_ingestor::models::{ValidationError, VehiclePosition};

// ── Helpers ──────────────────────────────────────────────────────────────────

fn base() -> VehiclePosition {
    VehiclePosition {
        vehicle_id: "bus-001".into(),
        route_id:   "R01".into(),
        lat:        9.9281,
        lon:        -84.0907,
        speed_kmh:  45.0,
        bearing:    Some(270.0),
        ts:         1_700_000_000_000,
    }
}

// ── Casos válidos ─────────────────────────────────────────────────────────────

#[test]
fn valid_position_passes_validation() {
    assert!(base().validate().is_ok());
}

#[test]
fn bearing_none_is_valid() {
    let mut p = base();
    p.bearing = None;
    assert!(p.validate().is_ok());
}

#[test]
fn speed_zero_is_valid() {
    let mut p = base();
    p.speed_kmh = 0.0;
    assert!(p.validate().is_ok());
}

#[test]
fn speed_at_max_limit_is_valid() {
    let mut p = base();
    p.speed_kmh = 200.0;
    assert!(p.validate().is_ok());
}

#[test]
fn boundary_lat_plus_90_is_valid() {
    let mut p = base();
    p.lat = 90.0;
    assert!(p.validate().is_ok());
}

#[test]
fn boundary_lat_minus_90_is_valid() {
    let mut p = base();
    p.lat = -90.0;
    assert!(p.validate().is_ok());
}

#[test]
fn bearing_at_zero_is_valid() {
    let mut p = base();
    p.bearing = Some(0.0);
    assert!(p.validate().is_ok());
}

#[test]
fn bearing_at_359_is_valid() {
    let mut p = base();
    p.bearing = Some(359.9);
    assert!(p.validate().is_ok());
}

// ── Casos inválidos ───────────────────────────────────────────────────────────

#[test]
fn empty_vehicle_id_fails() {
    let mut p = base();
    p.vehicle_id = "  ".into();
    assert!(matches!(p.validate(), Err(ValidationError::EmptyVehicleId)));
}

#[test]
fn empty_route_id_fails() {
    let mut p = base();
    p.route_id = String::new();
    assert!(matches!(p.validate(), Err(ValidationError::EmptyRouteId)));
}

#[test]
fn latitude_above_90_fails() {
    let mut p = base();
    p.lat = 90.1;
    assert!(matches!(p.validate(), Err(ValidationError::InvalidLatitude(_))));
}

#[test]
fn latitude_below_minus_90_fails() {
    let mut p = base();
    p.lat = -90.1;
    assert!(matches!(p.validate(), Err(ValidationError::InvalidLatitude(_))));
}

#[test]
fn longitude_above_180_fails() {
    let mut p = base();
    p.lon = 180.1;
    assert!(matches!(p.validate(), Err(ValidationError::InvalidLongitude(_))));
}

#[test]
fn longitude_below_minus_180_fails() {
    let mut p = base();
    p.lon = -180.1;
    assert!(matches!(p.validate(), Err(ValidationError::InvalidLongitude(_))));
}

#[test]
fn negative_speed_fails() {
    let mut p = base();
    p.speed_kmh = -1.0;
    assert!(matches!(p.validate(), Err(ValidationError::InvalidSpeed(_))));
}

#[test]
fn speed_above_200_fails() {
    let mut p = base();
    p.speed_kmh = 200.1;
    assert!(matches!(p.validate(), Err(ValidationError::InvalidSpeed(_))));
}

#[test]
fn bearing_360_fails() {
    let mut p = base();
    p.bearing = Some(360.0);
    assert!(matches!(p.validate(), Err(ValidationError::InvalidBearing(_))));
}

#[test]
fn negative_bearing_fails() {
    let mut p = base();
    p.bearing = Some(-1.0);
    assert!(matches!(p.validate(), Err(ValidationError::InvalidBearing(_))));
}

// ── Serialización / deserialización ──────────────────────────────────────────

#[test]
fn json_round_trip() {
    let original = base();
    let json = serde_json::to_string(&original).unwrap();
    let decoded: VehiclePosition = serde_json::from_str(&json).unwrap();

    assert_eq!(decoded.vehicle_id, original.vehicle_id);
    assert_eq!(decoded.route_id,   original.route_id);
    assert!((decoded.lat - original.lat).abs() < 1e-9);
    assert!((decoded.lon - original.lon).abs() < 1e-9);
    assert!((decoded.speed_kmh - original.speed_kmh).abs() < 1e-9);
    assert_eq!(decoded.ts, original.ts);
}

#[test]
fn deserialization_without_bearing_succeeds() {
    let json = r#"{
        "vehicle_id": "bus-001",
        "route_id":   "R01",
        "lat":        9.9281,
        "lon":        -84.0907,
        "speed_kmh":  30.0,
        "ts":         1700000000000
    }"#;
    let pos: VehiclePosition = serde_json::from_str(json).unwrap();
    assert!(pos.bearing.is_none());
    assert!(pos.validate().is_ok());
}

#[test]
fn redis_key_latest_format() {
    let key = base().redis_key_latest();
    assert_eq!(key, "transit:vehicle:bus-001:latest");
}

// ── Tests de integración con servicios (requieren docker compose up -d) ───────

/// Verifica que el ingestor puede almacenar una posición en Redis.
/// Ejecutar con: cargo test -- --ignored
#[tokio::test]
#[ignore = "requiere Redis en localhost:6379"]
async fn redis_sink_stores_position() {
    use rust_ingestor::redis_sink::RedisSink;

    let sink = RedisSink::new("redis://localhost:6379").unwrap();
    let pos  = base();

    sink.publish(&pos).await.expect("publish no debe fallar con Redis disponible");

    // Verificar que la clave existe en Redis
    let client = redis::Client::open("redis://localhost:6379").unwrap();
    let mut conn = client.get_multiplexed_async_connection().await.unwrap();
    let value: Option<String> = redis::cmd("GET")
        .arg(pos.redis_key_latest())
        .query_async(&mut conn)
        .await
        .unwrap();

    assert!(value.is_some(), "la clave latest debe existir tras publish()");
    let stored: VehiclePosition = serde_json::from_str(&value.unwrap()).unwrap();
    assert_eq!(stored.vehicle_id, pos.vehicle_id);
}
