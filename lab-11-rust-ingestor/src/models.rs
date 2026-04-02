use serde::{Deserialize, Serialize};
use std::fmt;

/// Posición GPS de un vehículo publicada vía MQTT.
///
/// Payload JSON esperado en el topic `transit/vehicles/{vehicle_id}/position`:
/// ```json
/// {
///   "vehicle_id": "bus-001",
///   "route_id":   "R01",
///   "lat":        9.9281,
///   "lon":        -84.0907,
///   "speed_kmh":  45.0,
///   "bearing":    270.0,
///   "ts":         1700000000000
/// }
/// ```
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct VehiclePosition {
    pub vehicle_id: String,
    pub route_id:   String,
    pub lat:        f64,
    pub lon:        f64,
    pub speed_kmh:  f64,
    pub bearing:    Option<f64>,
    /// Timestamp Unix en milisegundos.
    pub ts: i64,
}

/// Errores de validación semántica de una posición GPS.
#[derive(Debug)]
pub enum ValidationError {
    EmptyVehicleId,
    EmptyRouteId,
    InvalidLatitude(f64),
    InvalidLongitude(f64),
    InvalidSpeed(f64),
    InvalidBearing(f64),
}

impl fmt::Display for ValidationError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::EmptyVehicleId        => write!(f, "vehicle_id no puede estar vacío"),
            Self::EmptyRouteId          => write!(f, "route_id no puede estar vacío"),
            Self::InvalidLatitude(v)    => write!(f, "latitud {v:.6} fuera de rango [-90, 90]"),
            Self::InvalidLongitude(v)   => write!(f, "longitud {v:.6} fuera de rango [-180, 180]"),
            Self::InvalidSpeed(v)       => write!(f, "speed_kmh {v:.1} fuera de rango [0, 200]"),
            Self::InvalidBearing(v)     => write!(f, "bearing {v:.1} fuera de rango [0, 360)"),
        }
    }
}

impl std::error::Error for ValidationError {}

impl VehiclePosition {
    /// Valida que todos los campos estén dentro de rangos aceptables.
    /// Velocidad máxima: 200 km/h (límite físico para un bus).
    pub fn validate(&self) -> Result<(), ValidationError> {
        if self.vehicle_id.trim().is_empty() {
            return Err(ValidationError::EmptyVehicleId);
        }
        if self.route_id.trim().is_empty() {
            return Err(ValidationError::EmptyRouteId);
        }
        if !(-90.0..=90.0).contains(&self.lat) {
            return Err(ValidationError::InvalidLatitude(self.lat));
        }
        if !(-180.0..=180.0).contains(&self.lon) {
            return Err(ValidationError::InvalidLongitude(self.lon));
        }
        if !(0.0..=200.0).contains(&self.speed_kmh) {
            return Err(ValidationError::InvalidSpeed(self.speed_kmh));
        }
        if let Some(b) = self.bearing {
            if !(0.0..360.0).contains(&b) {
                return Err(ValidationError::InvalidBearing(b));
            }
        }
        Ok(())
    }

    /// Clave Redis para la última posición conocida del vehículo (TTL 5 min).
    pub fn redis_key_latest(&self) -> String {
        format!("transit:vehicle:{}:latest", self.vehicle_id)
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn valid_pos() -> VehiclePosition {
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

    #[test]
    fn valid_position_passes() {
        assert!(valid_pos().validate().is_ok());
    }

    #[test]
    fn bearing_none_passes() {
        let mut p = valid_pos();
        p.bearing = None;
        assert!(p.validate().is_ok());
    }

    #[test]
    fn redis_key_format() {
        let key = valid_pos().redis_key_latest();
        assert_eq!(key, "transit:vehicle:bus-001:latest");
    }
}
