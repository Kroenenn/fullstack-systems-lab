use rust_ingestor::{
    models::VehiclePosition,
    mqtt,
    redis_sink::RedisSink,
};
use rumqttc::{Event, Packet};
use tracing::{error, info, warn};

/// Ingestor de telemetría GPS.
///
/// Flujo:
///   NanoMQ (MQTT) → parse JSON → VehiclePosition.validate() → RedisSink.publish()
///
/// Variables de entorno:
///   MQTT_HOST   — hostname del broker MQTT  (default: localhost)
///   MQTT_PORT   — puerto MQTT               (default: 1883)
///   REDIS_URL   — URL de conexión a Redis   (default: redis://localhost:6379)
///   RUST_LOG    — nivel de logging          (default: info)
#[tokio::main]
async fn main() -> anyhow::Result<()> {
    // Inicializar logging estructurado; lee RUST_LOG, cae a "info" si no está definido.
    tracing_subscriber::fmt()
        .with_env_filter(
            tracing_subscriber::EnvFilter::try_from_default_env()
                .unwrap_or_else(|_| tracing_subscriber::EnvFilter::new("info")),
        )
        .init();

    let mqtt_host  = std::env::var("MQTT_HOST").unwrap_or_else(|_| "localhost".into());
    let mqtt_port: u16 = std::env::var("MQTT_PORT")
        .unwrap_or_else(|_| "1883".into())
        .parse()?;
    let redis_url  = std::env::var("REDIS_URL")
        .unwrap_or_else(|_| "redis://localhost:6379".into());

    info!(
        mqtt_host  = %mqtt_host,
        mqtt_port,
        redis_url  = %redis_url,
        topic      = mqtt::POSITION_TOPIC,
        "ingestor iniciando"
    );

    let sink = RedisSink::new(&redis_url)?;
    let (client, mut eventloop) = mqtt::create_client(&mqtt_host, mqtt_port, "rust-ingestor");

    // La suscripción se encola; el event loop la procesa en el primer poll().
    client.subscribe(mqtt::POSITION_TOPIC, mqtt::TOPIC_QOS).await?;

    info!(topic = mqtt::POSITION_TOPIC, "suscrito al topic MQTT");

    loop {
        match eventloop.poll().await {
            Ok(Event::Incoming(Packet::ConnAck(_))) => {
                info!("conectado al broker MQTT");
            }

            Ok(Event::Incoming(Packet::Publish(msg))) => {
                match serde_json::from_slice::<VehiclePosition>(&msg.payload) {
                    Ok(pos) => match pos.validate() {
                        Ok(()) => {
                            if let Err(e) = sink.publish(&pos).await {
                                error!(
                                    vehicle_id = %pos.vehicle_id,
                                    error      = %e,
                                    "error al almacenar posición en Redis"
                                );
                            }
                        }
                        Err(e) => {
                            warn!(
                                vehicle_id = %pos.vehicle_id,
                                error      = %e,
                                "posición descartada: validación fallida"
                            );
                        }
                    },
                    Err(e) => {
                        warn!(
                            topic = %msg.topic,
                            error = %e,
                            "payload inválido: no se pudo deserializar como VehiclePosition"
                        );
                    }
                }
            }

            Ok(_) => {
                // Otros eventos MQTT (SubAck, PingResp, etc.) se ignoran.
            }

            Err(e) => {
                // rumqttc reintenta la conexión automáticamente al continuar el loop.
                error!(error = %e, "error en el event loop MQTT, reintentando en 5s");
                tokio::time::sleep(tokio::time::Duration::from_secs(5)).await;
            }
        }
    }
}
