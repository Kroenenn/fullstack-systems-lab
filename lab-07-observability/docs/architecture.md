# Lab 07 — Arquitectura y Funcionamiento

Este documento explica el pipeline de observabilidad: cómo fluyen las métricas desde Django hasta los dashboards de Grafana.

---

## Visión General

```
┌──────────────────────────────────────────────────────────────────┐
│                         Docker Network                           │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │              Django (puerto 8002)                          │  │
│  │                                                            │  │
│  │  Request ──▶ TransitMetricsMiddleware ──▶ View            │  │
│  │                      │                                     │  │
│  │          transit_request_duration_seconds                  │  │
│  │          (histograma custom por endpoint)                  │  │
│  │                                                            │  │
│  │  GET /metrics ──▶ django-prometheus ──▶ formato Prometheus│  │
│  └──────────────────────────────┬──────────────────────────── ┘  │
│                                 │ scrape /metrics                │
│                                 ▼                                │
│  ┌──────────────────┐   ┌──────────────────┐                     │
│  │   Prometheus     │──▶│     Grafana     │                     │
│  │   (puerto 9090)  │   │  (puerto 3001)   │                     │
│  │   scrape + store │   │  dashboards      │                     │
│  └──────────────────┘   └──────────────────┘                     │
│                                                                  │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │         OTel Collector (puertos 4317/4318/8889)            │  │
│  │  Recibe traces OTLP ──▶ exporta métricas a Prometheus     │   │
│  └────────────────────────────────────────────────────────────┘  │
└──────────────────────────────────────────────────────────────────┘
```

---

## Componentes

### django-prometheus — Métricas Automáticas

Añadir `django_prometheus` a `INSTALLED_APPS` y sus middlewares activa automáticamente:
- Contadores de peticiones HTTP por método, path y status code
- Histogramas de latencia HTTP
- Métricas de modelos (inserts, updates, deletes)
- Métricas de migraciones pendientes/aplicadas
- Métricas de proceso Python (GC, memoria, CPU)

Todo en `/metrics` en formato Prometheus (texto plano con `# HELP` y `# TYPE`).

### `middleware.py` — Métrica Custom

`TransitMetricsMiddleware` registra `transit_request_duration_seconds`, un histograma adicional específico del dominio:

```python
TRANSIT_ENDPOINTS = {"/api/routes/", "/api/routes/<id>/", "/api/stops/"}

histogram.labels(endpoint=endpoint, method=method).observe(duration)
```

La diferencia con las métricas automáticas de django-prometheus: esta métrica solo registra endpoints de transporte y agrupa `/api/routes/1/`, `/api/routes/2/` bajo la etiqueta `"/api/routes/<id>/"`, lo que hace las queries PromQL más limpias.

### Prometheus — Scraping y Storage

Prometheus hace polling a `/metrics` cada 15 segundos (configurado en `prometheus.yml`). Almacena las series temporales en TSDB (Time Series Database) local. Las queries se hacen en PromQL.

```yaml
scrape_configs:
  - job_name: django
    static_configs:
      - targets: ["django:8002"]
  - job_name: otel-collector
    static_configs:
      - targets: ["otel-collector:8889"]
```

### Grafana — Dashboards como Código

El dashboard `transit-overview.json` se monta como volumen y Grafana lo carga al iniciar mediante provisioning:

```yaml
# grafana/provisioning/dashboards/default.yml
providers:
  - name: default
    folder: SIMOVI
    options:
      path: /var/lib/grafana/dashboards
```

Los 4 paneles del dashboard:

| Panel | Query PromQL |
|---|---|
| Peticiones HTTP/s | `rate(django_http_requests_total_by_method_total[1m])` |
| Latencia p95 (ms) | `histogram_quantile(0.95, rate(django_http_request_duration_seconds_bucket[1m])) * 1000` |
| Tasa de errores 5xx | `rate(django_http_responses_total_by_status_class_total{status_class="5xx"}[1m])` |
| Latencia endpoints (p95) | `histogram_quantile(0.95, rate(transit_request_duration_seconds_bucket[1m]))` |

### OTel Collector — Pipeline de Traces

Recibe traces del SDK de OpenTelemetry instrumentado en Django (`opentelemetry-instrumentation-django`), los procesa y los exporta. En este lab exporta como métricas Prometheus (puerto 8889) además de logging.

---

## Flujo de una Petición Instrumentada

```
Cliente
  │ GET /api/routes/
  ▼
Django middleware stack
  │ PrometheusBeforeMiddleware (inicia timer)
  │ TransitMetricsMiddleware (inicia timer custom)
  │ OpenTelemetry middleware (inicia span)
  │
  ▼ View ejecuta queryset
  │
  │ OpenTelemetry middleware (cierra span → envía a OTel Collector)
  │ TransitMetricsMiddleware (cierra timer → observe histogram)
  │ PrometheusAfterMiddleware (incrementa contadores)
  ▼
Response → Cliente

/metrics (scrapeado por Prometheus c/15s)
  ▼
Prometheus TSDB
  ▼
Grafana dashboard (refresh c/10s)
```

---

## `makemigrations` con Label Explícito

La app `lab07.apps.routes` tiene `AppConfig.label = "lab07_routes"` para evitar colisión de nombres con otras apps `routes` del repositorio. Django requiere el label explícito en `makemigrations`:

```bash
python manage.py makemigrations lab07_routes
```

Sin el label, Django reporta "No changes detected" aunque la app tenga modelos nuevos.

---

## Decisiones de Diseño

| Decisión | Alternativa | Razón |
|---|---|---|
| django-prometheus | prometheus_client manual | Instrumentación automática sin modificar vistas; métricas de Django listas en una línea |
| Middleware custom | django-prometheus solo | La métrica `transit_request_duration_seconds` agrupa paths dinámicos (`/routes/<id>/`) — django-prometheus registra la URL completa |
| Grafana provisioning (JSON) | Configurar dashboards en UI | El dashboard como código es reproducible; el volumen se monta al iniciar, sin configuración manual |
| OTel Collector | Exportar traces directo a Jaeger | El Collector desacopla la app del backend de trazas; se puede cambiar el destino sin tocar el código |
| Puerto 8002 | Puerto 8000 | Evita colisión con Labs 02 y 03 que ya usan 8000/8001 |
| Puerto 3001 para Grafana | Puerto 3000 estándar | Evita colisión con Lab 06 (Nuxt) que usa 3000 |
