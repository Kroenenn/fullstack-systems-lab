/// Simulador GPS para demostrar el ingestor.
///
/// Publica posiciones de 3 buses ficticios cada PUBLISH_INTERVAL_MS milisegundos
/// en el topic `transit/vehicles/{vehicle_id}/position`.
///
/// Variables de entorno:
///   MQTT_HOST            — hostname del broker (default: localhost)
///   MQTT_PORT            — puerto MQTT         (default: 1883)
///   PUBLISH_INTERVAL_MS  — intervalo ms        (default: 1000)
use rust_ingestor::models::VehiclePosition;
use rumqttc::{AsyncClient, MqttOptions, QoS};
use std::time::Duration;
use tokio::time::sleep;

// ── Generador de números pseudo-aleatorios (LCG) ─────────────────────────────
// Evita añadir la dependencia `rand` para un uso tan acotado.

struct Lcg(u64);

impl Lcg {
    fn new() -> Self {
        use std::time::{SystemTime, UNIX_EPOCH};
        let seed = SystemTime::now()
            .duration_since(UNIX_EPOCH)
            .unwrap()
            .subsec_nanos() as u64;
        Self(seed ^ 0xdeadbeef_cafebabe)
    }

    /// Devuelve un f64 en [0, 1).
    fn next_f64(&mut self) -> f64 {
        self.0 = self.0
            .wrapping_mul(6_364_136_223_846_793_005)
            .wrapping_add(1_442_695_040_888_963_407);
        (self.0 >> 33) as f64 / (u32::MAX as f64 + 1.0)
    }

    /// Devuelve un f64 en [min, max).
    fn range(&mut self, min: f64, max: f64) -> f64 {
        min + self.next_f64() * (max - min)
    }
}

// ── Simulador de bus ──────────────────────────────────────────────────────────

struct Bus {
    vehicle_id: &'static str,
    route_id:   &'static str,
    lat:        f64,
    lon:        f64,
    bearing:    f64,
    speed_kmh:  f64,
}

impl Bus {
    fn new(vehicle_id: &'static str, route_id: &'static str, lat: f64, lon: f64, bearing: f64) -> Self {
        Self { vehicle_id, route_id, lat, lon, bearing, speed_kmh: 40.0 }
    }

    /// Avanza ~50 m en la dirección actual con pequeñas variaciones de rumbo y velocidad.
    fn step(&mut self, rng: &mut Lcg) {
        let delta = 0.0005_f64; // ~55 m por paso
        let rad   = self.bearing.to_radians();
        self.lat  += delta * rad.cos();
        self.lon  += delta * rad.sin();

        self.speed_kmh = (self.speed_kmh + rng.range(-3.0, 3.0)).clamp(5.0, 80.0);
        self.bearing   = (self.bearing   + rng.range(-5.0, 5.0)).rem_euclid(360.0);
    }

    fn to_position(&self) -> VehiclePosition {
        VehiclePosition {
            vehicle_id: self.vehicle_id.into(),
            route_id:   self.route_id.into(),
            lat:        (self.lat  * 1e6).round() / 1e6,
            lon:        (self.lon  * 1e6).round() / 1e6,
            speed_kmh:  (self.speed_kmh * 10.0).round() / 10.0,
            bearing:    Some((self.bearing * 10.0).round() / 10.0),
            ts:         chrono::Utc::now().timestamp_millis(),
        }
    }

    fn topic(&self) -> String {
        format!("transit/vehicles/{}/position", self.vehicle_id)
    }
}

// ── Entry point ──────────────────────────────────────────────────────────────

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    let mqtt_host = std::env::var("MQTT_HOST").unwrap_or_else(|_| "localhost".into());
    let mqtt_port: u16 = std::env::var("MQTT_PORT")
        .unwrap_or_else(|_| "1883".into())
        .parse()?;
    let interval_ms: u64 = std::env::var("PUBLISH_INTERVAL_MS")
        .unwrap_or_else(|_| "1000".into())
        .parse()?;

    let mut options = MqttOptions::new("rust-publisher", &mqtt_host, mqtt_port);
    options.set_keep_alive(Duration::from_secs(30));
    options.set_clean_session(true);

    let (client, mut eventloop) = AsyncClient::new(options, 10);

    // El event loop corre en su propio task; el publisher sólo necesita escribir.
    tokio::spawn(async move {
        loop {
            if let Err(e) = eventloop.poll().await {
                eprintln!("[publisher] event loop error: {e}");
                sleep(Duration::from_secs(2)).await;
            }
        }
    });

    // Esperar a que el broker esté disponible antes de publicar.
    sleep(Duration::from_secs(2)).await;
    println!("[publisher] conectado a {mqtt_host}:{mqtt_port} — publicando cada {interval_ms}ms");

    let mut rng = Lcg::new();

    // Tres buses en distintas rutas del Gran Área Metropolitana de Costa Rica.
    let mut buses = vec![
        Bus::new("bus-001", "R01", 9.9281, -84.0907, 45.0),   // San José → Cartago
        Bus::new("bus-002", "R02", 9.9560, -84.1320, 135.0),  // San José → Heredia
        Bus::new("bus-003", "R03", 9.9000, -84.1500, 270.0),  // San José → Alajuela
    ];

    let mut count: u64 = 0;

    loop {
        for bus in &mut buses {
            bus.step(&mut rng);
            let pos     = bus.to_position();
            let payload = serde_json::to_string(&pos)?;
            let topic   = bus.topic();

            client
                .publish(&topic, QoS::AtLeastOnce, false, payload.as_bytes())
                .await?;
        }

        count += 1;
        if count % 10 == 0 {
            println!("[publisher] {count} ciclos publicados (3 posiciones/ciclo)");
        }

        sleep(Duration::from_millis(interval_ms)).await;
    }
}
