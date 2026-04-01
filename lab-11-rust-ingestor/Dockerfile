# ─────────────────────────────────────────────────────────────────────────────
# Etapa 1 — Compilación
# Compila todos los binarios del workspace en modo release.
# ─────────────────────────────────────────────────────────────────────────────
FROM rust:1-slim AS builder

WORKDIR /app

# Copiar manifiestos primero para aprovechar la caché de capas de Docker:
# si solo cambia el código fuente (no Cargo.toml/Cargo.lock), el paso de
# descarga de dependencias se reutiliza.
COPY Cargo.toml Cargo.lock* ./

# Crear stubs mínimos para que `cargo fetch` pueda resolver el grafo de deps.
RUN mkdir -p src/bin && \
    echo 'fn main() {}' > src/main.rs && \
    echo 'fn main() {}' > src/bin/publisher.rs && \
    printf '' > src/lib.rs && \
    printf '' > src/models.rs && \
    printf '' > src/mqtt.rs && \
    printf '' > src/redis_sink.rs

RUN cargo build --release --bin ingestor --bin publisher 2>/dev/null || true

# Copiar el código fuente real y recompilar solo los artefactos modificados.
COPY src/ src/
RUN touch src/lib.rs src/main.rs src/models.rs src/mqtt.rs src/redis_sink.rs \
         src/bin/publisher.rs && \
    cargo build --release --bin ingestor --bin publisher

# ─────────────────────────────────────────────────────────────────────────────
# Etapa 2a — Imagen del ingestor
# ─────────────────────────────────────────────────────────────────────────────
FROM debian:bookworm-slim AS ingestor

RUN apt-get update && apt-get install -y --no-install-recommends \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

COPY --from=builder /app/target/release/ingestor /usr/local/bin/ingestor

ENV MQTT_HOST=localhost \
    MQTT_PORT=1883 \
    REDIS_URL=redis://localhost:6379 \
    RUST_LOG=info

CMD ["ingestor"]

# ─────────────────────────────────────────────────────────────────────────────
# Etapa 2b — Imagen del publisher (simulador GPS)
# ─────────────────────────────────────────────────────────────────────────────
FROM debian:bookworm-slim AS publisher

COPY --from=builder /app/target/release/publisher /usr/local/bin/publisher

ENV MQTT_HOST=localhost \
    MQTT_PORT=1883 \
    PUBLISH_INTERVAL_MS=1000

CMD ["publisher"]
