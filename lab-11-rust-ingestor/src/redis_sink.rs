use crate::models::VehiclePosition;
use tracing::info;

/// Escribe posiciones GPS validadas en Redis.
///
/// Por cada posición se realizan dos operaciones:
/// 1. `SET transit:vehicle:{id}:latest <json> EX 300`  — última posición conocida (TTL 5 min)
/// 2. `XADD transit:positions MAXLEN ~ 1000 * ...`     — stream acotado a ~1000 entradas
pub struct RedisSink {
    client: redis::Client,
}

impl RedisSink {
    pub fn new(url: &str) -> anyhow::Result<Self> {
        let client = redis::Client::open(url)?;
        Ok(Self { client })
    }

    pub async fn publish(&self, pos: &VehiclePosition) -> anyhow::Result<()> {
        let mut conn = self.client.get_multiplexed_async_connection().await?;

        let json = serde_json::to_string(pos)?;

        // Última posición conocida: expira en 5 minutos si el vehículo deja de reportar.
        let _: () = redis::cmd("SET")
            .arg(pos.redis_key_latest())
            .arg(&json)
            .arg("EX")
            .arg(300i64)
            .query_async(&mut conn)
            .await?;

        // Stream histórico acotado: permite consultar las últimas N posiciones globales.
        let lat_s    = pos.lat.to_string();
        let lon_s    = pos.lon.to_string();
        let speed_s  = pos.speed_kmh.to_string();
        let ts_s     = pos.ts.to_string();

        let _: String = redis::cmd("XADD")
            .arg("transit:positions")
            .arg("MAXLEN").arg("~").arg(1000i64)
            .arg("*")
            .arg("vehicle_id").arg(pos.vehicle_id.as_str())
            .arg("route_id")  .arg(pos.route_id.as_str())
            .arg("lat")       .arg(lat_s.as_str())
            .arg("lon")       .arg(lon_s.as_str())
            .arg("speed_kmh") .arg(speed_s.as_str())
            .arg("ts")        .arg(ts_s.as_str())
            .query_async(&mut conn)
            .await?;

        info!(
            vehicle_id = %pos.vehicle_id,
            route_id   = %pos.route_id,
            lat        = pos.lat,
            lon        = pos.lon,
            speed_kmh  = pos.speed_kmh,
            "posición almacenada"
        );

        Ok(())
    }
}
