# Lab 05 — GraphQL + Cache: Strawberry + Redis

API GraphQL sobre Django para consultar rutas, paradas y horarios de transporte público. Implementa DataLoaders para resolver el problema N+1 y caching de queries en Redis.

---

## Stack

| Componente | Tecnología |
|---|---|
| **Lenguaje** | Python 3.12 |
| **Framework** | Django 5 |
| **GraphQL** | Strawberry GraphQL |
| **Cache** | Redis · django-redis |
| **Base de datos** | PostgreSQL 16 |
| **Tests** | pytest · pytest-django · pytest-asyncio |
| **Infraestructura** | Docker · Docker Compose · uv |

---

## Conceptos Demostrados

### GraphQL vs REST
GraphQL permite al cliente especificar exactamente qué campos necesita en cada consulta, eliminando el *over-fetching* (recibir más datos de los necesarios) y el *under-fetching* (necesitar múltiples requests). En lugar de múltiples endpoints REST, un único endpoint `/graphql/` atiende todas las operaciones.

### Problema N+1 y DataLoaders
Sin optimización, resolver `routes { stops { schedules } }` dispara una query por cada ruta y otra por cada parada. Los **DataLoaders** agrupan todas las solicitudes de un mismo nivel en una única query SQL (*batching*), reduciendo N+1 queries a 1.

### Caching en Redis
Las queries de lectura (`routes`, `route`) almacenan su resultado en Redis con TTL de 5 minutos. Las mutaciones (`createRoute`) invalidan las claves afectadas. Esto descarga la base de datos ante tráfico repetitivo.

---

## Estructura

```
lab-05-graphql-cache/
├── docker-compose.yml
├── Dockerfile
├── manage.py
├── pyproject.toml
├── config/
│   ├── settings.py
│   ├── urls.py
│   └── wsgi.py
└── apps/
    └── transit/
        ├── models.py          # Route · Stop · Schedule
        ├── schema.py          # Strawberry types · Query · Mutation
        ├── dataloaders.py     # StopsByRoute · SchedulesByStop
        └── tests/
            ├── conftest.py
            └── test_queries.py
docs/
└── architecture.md      # Arquitectura, flujo de datos y decisiones de diseño
```

---

## Servicios Docker

| Servicio | Puerto (host) | Descripción |
|---|---|---|
| `web` | 8005 | Django + Strawberry GraphQL |
| `db` | 5434 | PostgreSQL 16 |
| `redis` | 6380 | Redis 7 (cache) |

---

## Inicio Rápido

```bash
# Levantar servicios
docker compose up -d

# Crear tablas en la base de datos (primera vez)
docker compose exec web python manage.py makemigrations transit
docker compose exec web python manage.py migrate

# Correr tests
docker compose exec web pytest -v

# Acceder al playground interactivo
# http://localhost:8005/graphql/
```

> **Nota:** `--no-migrations` en `pyproject.toml` aplica únicamente a pytest (crea las tablas directamente desde los modelos). Para el servidor es necesario ejecutar las migraciones con los comandos anteriores.

### Cargar datos de prueba

```bash
docker compose exec web python manage.py shell
```

```python
from apps.transit.models import Route, Stop, Schedule

r = Route.objects.create(name="Ruta Escazú", origin="San José", destination="Escazú")
s1 = Stop.objects.create(name="Parada UCR", lat=9.9381, lon=-84.0505, route=r)
s2 = Stop.objects.create(name="Parada Sabana", lat=9.9320, lon=-84.0950, route=r)
Schedule.objects.create(route=r, stop=s1, departure_time="07:00", stop_order=1)
Schedule.objects.create(route=r, stop=s2, departure_time="07:20", stop_order=2)
```

---

## Queries de Ejemplo

### Listar rutas activas

```graphql
{
  routes(activeOnly: true) {
    id
    name
    origin
    destination
  }
}
```

### Ruta con paradas y horarios (DataLoader en acción)

```graphql
{
  route(id: "1") {
    name
    stops {
      name
      lat
      lon
      schedules {
        departureTime
        stopOrder
      }
    }
  }
}
```

### Paradas cercanas (Haversine)

```graphql
{
  stopsNearby(lat: 9.9337, lon: -84.0800, radiusKm: 0.5) {
    name
    lat
    lon
  }
}
```

### Crear ruta

```graphql
mutation {
  createRoute(
    name: "Ruta Exprés Cartago"
    origin: "San José"
    destination: "Cartago"
  ) {
    id
    name
    active
  }
}
```

---

## Qué Demuestra Este Laboratorio

- **API GraphQL funcional** con queries y mutations sobre modelos Django reales
- **DataLoaders** que eliminan el problema N+1 mediante batching automático de queries SQL
- **Caching en Redis** con invalidación selectiva en mutaciones
- **Resolvers async** que aprovechan el ORM asíncrono de Django 5
- **Distancia geoespacial** con Haversine sin dependencia de PostGIS
- **Tests async** con `pytest-asyncio` + `pytest-django` cubriendo queries, mutaciones y DataLoaders
