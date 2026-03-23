# Lab 07 — Observabilidad: Prometheus - Grafana - OpenTelemetry

Stack de monitoreo completo sobre el Django API del Lab 02. Expone métricas HTTP con `django-prometheus`, traces distribuidos con OpenTelemetry SDK, y un dashboard Grafana pre-configurado con paneles de peticiones/s, latencia y tasa de errores.

---

## Stack

| Componente | Tecnología |
|---|---|
| **Métricas** | Prometheus · django-prometheus |
| **Traces** | OpenTelemetry SDK · OTel Collector |
| **Visualización** | Grafana |
| **Aplicación instrumentada** | Django 5 (Lab 02 adaptado) |
| **Infraestructura** | Docker · Docker Compose |

---

## Conceptos Demostrados

### Métricas vs Traces
Las **métricas** (Prometheus) son agregados numéricos en el tiempo: cuántas peticiones por segundo, latencia promedio, tasa de errores. Los **traces** (OpenTelemetry) son registros detallados del recorrido de una petición individual a través del sistema, útiles para diagnóstico de latencia y errores específicos.

### django-prometheus
Middleware que instrumenta automáticamente Django exponiendo un endpoint `/metrics` en formato Prometheus. Registra contadores e histogramas de peticiones HTTP sin modificar el código de la aplicación.

### OpenTelemetry Collector
Componente que recibe traces del SDK, los procesa y los exporta a uno o más backends. Actúa como agente intermedio, desacoplando la aplicación del backend de observabilidad concreto.

### Grafana Dashboards como Código
El dashboard `transit-overview.json` se monta como volumen y Grafana lo carga automáticamente al iniciar mediante provisioning, sin necesidad de configuración manual en la UI.

---

## Estructura

```
lab-07-observability/
├── docker-compose.yml                        # 4 servicios: django, prometheus, grafana, otel-collector
├── Dockerfile                                # python:3.12-slim + uv; instala dependencias vía pyproject
├── manage.py
├── demo.sh                                   # Genera tráfico contra /api/routes/, /api/stops/ y /metrics
├── config/
│   ├── settings.py                           # INSTALLED_APPS: django_prometheus, OTel SDK, REST_FRAMEWORK JSON-only
│   ├── middleware.py                         # Middleware custom: registra transit_request_duration_seconds
│   ├── urls.py                               # /metrics (django-prometheus) · /api/ · /api-auth/
│   └── wsgi.py
├── lab07/
│   └── apps/
│       └── routes/
│           ├── models.py                     # Modelo Route (code, name, origin, destination, is_active)
│           ├── serializers.py                # RouteSerializer (DRF)
│           ├── views.py                      # RouteViewSet (ModelViewSet, solo lectura pública)
│           ├── urls.py                       # Router DRF → /api/routes/
│           └── apps.py                       # AppConfig con label="lab07_routes" (requerido para makemigrations)
├── prometheus/
│   └── prometheus.yml                        # Scrape jobs: django (:8002/metrics) · otel-collector (:8889/metrics)
├── grafana/
│   ├── provisioning/
│   │   ├── datasources/prometheus.yml        # Datasource Prometheus auto-provisionado
│   │   └── dashboards/default.yml            # Apunta al directorio de dashboards JSON
│   └── dashboards/
│       └── transit-overview.json             # 4 paneles: req/s · latencia p95 · errores 5xx · latencia por endpoint
└── otel/
    └── otel-collector-config.yml             # Receivers: OTLP gRPC/HTTP · Exporters: Prometheus + logging
docs/
└── architecture.md                           # Arquitectura, flujo de datos y decisiones de diseño
```

---

## Servicios Docker

| Servicio | Puerto (host) | Descripción |
|---|---|---|
| `django` | 8002 | Django instrumentado con django-prometheus + OTel |
| `prometheus` | 9090 | Prometheus (scraping + storage) |
| `grafana` | 3001 | Grafana (dashboards) |
| `otel-collector` | 4317, 4318 | OTel Collector (gRPC / HTTP) |

---

## Inicio Rápido

```bash
# Construir y levantar todo el stack
docker compose up -d --build

# Ver logs del Django instrumentado
docker compose logs -f django
```

### Primera vez: migraciones y datos de prueba

```bash
# Crear tablas (especificar el label de la app)
docker compose exec django python manage.py makemigrations lab07_routes
docker compose exec django python manage.py migrate

# Crear rutas de prueba
docker compose exec django python manage.py shell -c "
from lab07.apps.routes.models import Route
Route.objects.create(code='R01', name='Ruta Escazu', origin='San Jose', destination='Escazu')
Route.objects.create(code='R02', name='Ruta Cartago', origin='San Jose', destination='Cartago')
Route.objects.create(code='R03', name='Ruta Alajuela', origin='San Jose', destination='Alajuela')
"
```

> **Nota:** `makemigrations` sin argumentos no detecta la app automáticamente — se debe especificar el label `lab07_routes` explícitamente.

### Generar tráfico para poblar métricas

```bash
docker compose exec django bash demo.sh
```

> `bash demo.sh` debe correr **dentro del contenedor** (`docker compose exec django`). Desde Windows/Git Bash directo falla por el relay WSL2.

### Accesos

| Interfaz | URL | Credenciales |
|---|---|---|
| Django API | http://localhost:8002/api/routes/ | — |
| Métricas raw | http://localhost:8002/metrics | — |
| Prometheus | http://localhost:9090 | — |
| Grafana | http://localhost:3001 | admin / admin |

### Ver métricas en Grafana

1. Abrir http://localhost:3001
2. Iniciar sesión con `admin` / `admin`
3. Ir a **Dashboards → SIMOVI Transit Overview**

### Consultar en Prometheus

En http://localhost:9090, escribir en la barra de expresión y presionar **Execute**:

```promql
# Peticiones por segundo por método HTTP
rate(django_http_requests_total_by_method_total[1m])

# Latencia p95 de endpoints de transporte
histogram_quantile(0.95, rate(transit_request_duration_seconds_bucket[1m]))
```

---

## Métricas Disponibles

| Métrica | Tipo | Descripción |
|---|---|---|
| `django_http_requests_total` | Counter | Total de peticiones por método, path y status |
| `django_http_request_duration_seconds` | Histogram | Latencia de peticiones HTTP |
| `django_http_requests_latency_seconds` | Summary | Latencia por vista |
| `transit_request_duration_seconds` | Histogram | Métrica custom de latencia por ruta de transporte |

---

## Qué Demuestra Este Laboratorio

- **Instrumentación automática** de Django con `django-prometheus` sin modificar lógica de negocio
- **Traces distribuidos** con OpenTelemetry SDK exportados al OTel Collector
- **Pipeline de observabilidad** completo: aplicación → OTel Collector → Prometheus → Grafana
- **Dashboards como código** con provisioning automático de Grafana desde JSON
- **Métricas custom** con histogramas propios para latencia de endpoints de transporte
