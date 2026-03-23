# Lab 06 — Frontend: Nuxt 3 · Vue 3 · TypeScript · Nuxt UI

Dashboard de transporte público construido con Nuxt 3. Consume la API REST del Lab 02 (rutas y paradas) y posiciones de flota en tiempo real vía WebSocket del Lab 03 (`/ws/fleet/`).

---

## Stack

| Componente | Tecnología |
|---|---|
| **Framework** | Nuxt 3 |
| **UI** | Vue 3 · Nuxt UI |
| **Lenguaje** | TypeScript |
| **Mapa** | Leaflet · @nuxtjs/leaflet |
| **Gestor de paquetes** | pnpm |
| **Infraestructura** | Docker · Docker Compose · Node 20 |

---

## Conceptos Demostrados

### Nuxt 3 como BFF (Backend for Frontend)
Las server routes de Nuxt (`server/api/`) actúan como proxy entre el browser y los backends. Esto centraliza la gestión de headers, autenticación y transformación de respuestas sin exponer las URLs internas al cliente.

### Composables tipados
`useApi.ts` encapsula `$fetch` con tipos genéricos para todas las llamadas al backend DRF. `useWebSocket.ts` gestiona el ciclo de vida de la conexión WebSocket (apertura, reconexión, limpieza) como un composable reutilizable.

### Renderizado híbrido
Las páginas de listado usan `useFetch` con SSR para SEO y carga inicial rápida. Las vistas en tiempo real usan `onMounted` para conectar el WebSocket solo en el cliente.

---

## Estructura

```
lab-06-frontend-nuxt/
├── docker-compose.yml
├── Dockerfile
├── nuxt.config.ts
├── package.json
├── tsconfig.json
├── app.vue
├── pages/
│   ├── index.vue              # Dashboard principal con mapa
│   ├── routes/
│   │   ├── index.vue          # Lista de rutas (API DRF)
│   │   └── [id].vue           # Detalle de ruta con mapa Leaflet
│   └── live.vue               # Feed en tiempo real (WebSocket)
├── components/
│   ├── RouteCard.vue          # Tarjeta de ruta reutilizable
│   ├── MapView.vue            # Mapa Leaflet con paradas
│   └── LiveFeed.vue           # Lista de alertas en tiempo real
├── composables/
│   ├── useApi.ts              # Fetch wrapper tipado hacia el backend
│   └── useWebSocket.ts        # Gestión de conexión WebSocket
└── server/
    └── api/
        ├── routes.ts          # Proxy → Lab 02 DRF /api/routes/
        └── routes/[id].ts     # Proxy → Lab 02 DRF /api/routes/:id/
docs/
└── architecture.md            # Arquitectura, flujo de datos y decisiones de diseño
```

---

## Servicios Docker

| Servicio | Puerto (host) | Descripción |
|---|---|---|
| `web` | 3000 | Nuxt 3 (SSR + dev server) |
| Lab 02 `app` | 8000 | Django REST API (rutas, paradas) |
| Lab 03 `web` | 8001 | Django Channels / Daphne (WebSocket flota `ws://localhost:8001/ws/fleet/`) |

---

## Inicio Rápido

### 1. Levantar el Lab 02 (API de rutas)

```bash
cd ../lab-02-django-api
docker compose up -d
docker compose exec app python manage.py migrate
```

Crear datos de prueba:

```bash
docker compose exec app python manage.py shell -c "
from apps.routes.models import Route
Route.objects.create(code='R01', name='Ruta Escazu', origin='San Jose', destination='Escazu')
Route.objects.create(code='R02', name='Ruta Cartago', origin='San Jose', destination='Cartago')
Route.objects.create(code='R03', name='Ruta Alajuela', origin='San Jose', destination='Alajuela')
"
```

> **Nota:** PowerShell puede corromper caracteres acentuados en comandos inline. Si los nombres aparecen mal, use el Django Admin en `http://localhost:8000/admin/` para crear los datos.

### 2. Levantar el Lab 03 (WebSocket de flota)

```bash
cd ../lab-03-async-realtime
docker compose up -d
docker compose exec web python manage.py migrate
```

Simular posiciones de vehículos (con el browser en `/live` abierto):

```bash
docker compose exec web python manage.py shell -c "from apps.tasks.workers import ingest_vehicle_position; ingest_vehicle_position('BUS-001', 9.9337, -84.0800, 45.2, 180.0, '2026-03-21T12:00:00Z'); ingest_vehicle_position('BUS-002', 9.9381, -84.0505, 38.7, 90.0, '2026-03-21T12:00:00Z')"
```

> **Importante:** abra la página `/live` en el browser **antes** de correr el comando anterior. El WebSocket solo recibe los mensajes publicados mientras la conexión está activa.

### 3. Levantar el Lab 06

```bash
cd ../lab-06-frontend-nuxt
docker compose up -d

# Ver logs del servidor Nuxt
docker compose logs -f web

# Acceder al dashboard
# http://localhost:3000
```

---

## Páginas

### `/` — Dashboard
Vista principal con mapa centrado en San José, CR. Muestra un resumen de rutas activas y el estado del sistema.

### `/routes` — Lista de Rutas
Tabla con filtro por nombre y origen/destino. Consume el endpoint `GET /api/routes/` del Lab 02 a través del BFF de Nuxt.

### `/routes/[id]` — Detalle de Ruta
Mapa Leaflet con los marcadores de cada parada de la ruta. Muestra nombre, coordenadas y horarios asociados.

### `/live` — Flota en Tiempo Real
Tabla de posiciones de vehículos conectada por WebSocket al endpoint `ws://localhost:8001/ws/fleet/` del Lab 03. Cada vez que un vehículo publica una posición, la fila se actualiza en tiempo real sin recargar la página. Muestra vehículo, latitud, longitud, velocidad y hora de última actualización.

---

## Qué Demuestra Este Laboratorio

- **Nuxt 3 con TypeScript** end-to-end: páginas, componentes, composables y server routes tipados
- **Patrón BFF** con server routes de Nuxt como capa de proxy hacia múltiples backends
- **Composables reutilizables** para abstracción de HTTP y WebSocket
- **Leaflet integrado en Vue 3** con renderizado SSR-safe (carga dinámica en el cliente)
- **Consumo de API REST y WebSocket** desde el mismo frontend, conectando los Labs 02 y 03
