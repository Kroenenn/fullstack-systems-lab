use rumqttc::{AsyncClient, EventLoop, MqttOptions, QoS};
use std::time::Duration;

/// Topic MQTT al que el ingestor se suscribe.
/// El `+` es un wildcard de nivel único: coincide con cualquier vehicle_id.
pub const POSITION_TOPIC: &str = "transit/vehicles/+/position";

/// QoS utilizado tanto en suscripción como en publicación.
/// AtLeastOnce garantiza entrega sin duplicados excesivos para telemetría.
pub const TOPIC_QOS: QoS = QoS::AtLeastOnce;

/// Crea un cliente MQTT asíncrono y su event loop asociado.
///
/// El `capacity` del canal interno (10) es suficiente para el throughput
/// de este laboratorio (≤ 10 publicaciones/s).
pub fn create_client(host: &str, port: u16, client_id: &str) -> (AsyncClient, EventLoop) {
    let mut options = MqttOptions::new(client_id, host, port);
    options.set_keep_alive(Duration::from_secs(30));
    options.set_clean_session(true);

    AsyncClient::new(options, 10)
}
